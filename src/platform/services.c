// Byte transport for explicitly requested local language tools. The K1
// workspace owns request IDs, document versions, timeouts and edit policy.
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

enum {
    MAX_HEADER = 8192, MAX_MESSAGE = 4 * 1024 * 1024,
    MAX_FORMAT = 512 * 1024, MAX_QUEUE = 8 * 1024 * 1024,
    TICK_BYTES = 256 * 1024
};

struct bytes { unsigned char *data; size_t len, cap; };
struct child {
    pid_t pid;
    int input, output, server, sent, eof, status, provider, ready_owner;
    uint64_t shutdown_deadline;
    struct bytes pending, received;
};

uint64_t red_millis(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (uint64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static int reserve(struct bytes *b, size_t add, size_t limit) {
    if (add > limit - b->len) return -2;
    size_t need = b->len + add;
    if (need <= b->cap) return 0;
    size_t capacity = b->cap ? b->cap : 4096;
    while (capacity < need) capacity *= 2;
    if (capacity > limit) capacity = limit;
    void *next = realloc(b->data, capacity);
    if (!next) return -1;
    b->data = next;
    b->cap = capacity;
    return 0;
}

static void consume(struct bytes *b, size_t n) {
    b->len -= n;
    if (b->len) memmove(b->data, b->data+n, b->len);
}

static int nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL);
    return flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0 ||
           fcntl(fd, F_SETFD, FD_CLOEXEC) < 0;
}

// On macOS an anonymous pipe under pressure can accept only 512 bytes
// per nonblocking poll. Size each local stream for a full transfer tick
// so large snapshots can finish without spinning or extending deadlines.
static int channel(int ends[2]) {
    int size = TICK_BYTES;
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, ends)) return -1;
    if (setsockopt(ends[0], SOL_SOCKET, SO_RCVBUF, &size, sizeof size) ||
        setsockopt(ends[1], SOL_SOCKET, SO_SNDBUF, &size, sizeof size) ||
        shutdown(ends[0], SHUT_WR)) return -1;
    return 0;
}

// Captured stdout/stderr and framed replies need the same nonblocking
// reader. The producer retains blocking writes for backpressure.
int red_output_channel(int ends[2]) {
    return channel(ends) || ends[0] <= STDERR_FILENO || nonblocking(ends[0]) ||
           fcntl(ends[1], F_SETFD, FD_CLOEXEC);
}

static struct child *start_child(const char *path, const char *directory, int server,
                                 char *const environment[]) {
    struct stat st;
    if (!path || *path != '/' || !directory || *directory != '/' ||
        stat(path, &st) || !S_ISREG(st.st_mode)) return NULL;
    int in[2] = {-1,-1}, out[2] = {-1,-1};
    struct child *c = calloc(1, sizeof *c);
    if (!c) return NULL;
    posix_spawn_file_actions_t actions;
    posix_spawnattr_t attr;
    if (channel(in) || red_output_channel(out) || in[0] <= STDERR_FILENO ||
        nonblocking(in[1])) goto fail;
    int yes = 1;
    if (setsockopt(in[1], SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes)) goto fail;
    if (posix_spawn_file_actions_init(&actions)) goto fail;
    if (posix_spawnattr_init(&attr)) {
        posix_spawn_file_actions_destroy(&actions);
        goto fail;
    }
    sigset_t defaults, mask;
    sigemptyset(&defaults);
    sigaddset(&defaults, SIGPIPE);
    sigaddset(&defaults, SIGXFSZ);
    sigemptyset(&mask);
    char *argv[] = {(char *)path,NULL};
    int err = posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETPGROUP |
              POSIX_SPAWN_SETSIGDEF | POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_CLOEXEC_DEFAULT) ||
              posix_spawnattr_setpgroup(&attr, 0) ||
              posix_spawnattr_setsigdefault(&attr, &defaults) ||
              posix_spawnattr_setsigmask(&attr, &mask) ||
              posix_spawn_file_actions_adddup2(&actions, in[0], STDIN_FILENO) ||
              posix_spawn_file_actions_adddup2(&actions, out[1], STDOUT_FILENO) ||
              posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0) ||
              posix_spawn_file_actions_addchdir_np(&actions, directory) ||
              posix_spawn(&c->pid, path, &actions, &attr, argv, environment);
    posix_spawnattr_destroy(&attr);
    posix_spawn_file_actions_destroy(&actions);
    if (err) goto fail;
    close(in[0]);
    close(out[1]);
    c->input = in[1];
    c->output = out[0];
    c->server = server;
    return c;
fail:
    for (int i = 0; i < 2; i++) {
        if (in[i] >= 0) close(in[i]);
        if (out[i] >= 0) close(out[i]);
    }
    free(c);
    return NULL;
}

struct child *red_child_start(const char *path, const char *directory, int server) {
    return start_child(path, directory, server, environ);
}

// No working tree, credentials or model configuration inherited from
// the editor. This executable is still a user-selected trusted program.
struct child *red_provider_start(const char *path) {
    char *env[] = {"PATH=/usr/bin:/bin", "LANG=en_US.UTF-8", NULL};
    struct child *c = start_child(path, "/", 1, env);
    if (c) c->provider = 1;
    return c;
}

static int pump(struct child *c) {
    if (c->input < 0) return 0;
    struct bytes *b = &c->pending;
    size_t sent = 0;
    while (sent < b->len && sent < TICK_BYTES) {
        size_t remaining = b->len - sent;
        if (remaining > TICK_BYTES - sent) remaining = TICK_BYTES - sent;
        ssize_t n = write(c->input, b->data+sent, remaining);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;
        if (n <= 0) return -1;
        sent += (size_t)n;
    }
    if (sent) consume(b,sent);
    if (!b->len && !c->server && c->sent) {
        close(c->input);
        c->input = -1;
    }
    return 0;
}

int red_child_send(struct child *c, const unsigned char *data, size_t len) {
    if (!c || c->input < 0 || (!data && len) || (!c->server && c->sent)) return -1;
    if (len > MAX_MESSAGE) return -2;
    char header[64];
    int n = c->server ? snprintf(header, sizeof header,"Content-Length: %zu\r\n\r\n",len) : 0;
    if (n < 0 || (size_t)n >= sizeof header) return -1;
    struct bytes *b = &c->pending;
    int rc = reserve(b, len + n, MAX_QUEUE);
    if (rc) return rc;
    if (n) memcpy(b->data+b->len,header,n);
    if (len) memcpy(b->data+b->len+n,data,len);
    b->len += n+len;
    c->sent = 1;
    return pump(c);
}

static int frame(struct bytes *b, unsigned char *out, size_t capacity) {
    size_t end = 0;
    for (size_t i = 3; i < b->len && i < MAX_HEADER; i++) {
        if (!memcmp(b->data+i-3, "\r\n\r\n", 4)) { end=i+1; break; }
    }
    if (!end) return b->len >= MAX_HEADER ? -1 : 0;
    char header[MAX_HEADER+1];
    if (memchr(b->data, 0, end)) return -1;
    memcpy(header, b->data, end);
    header[end] = 0;
    size_t length = 0;
    char *cursor = header;
    while (*cursor && *cursor != '\r') {
        char *line = cursor;
        cursor = strstr(line, "\r\n");
        if (!cursor) return -1;
        *cursor = 0;
        cursor += 2;
        if (strncasecmp(line, "Content-Length:",15)) continue;
        if (length) return -1;
        line += 15;
        while (*line == ' ' || *line == '\t') line++;
        for (; *line >= '0' && *line <= '9'; line++) {
            length = length * 10 + (size_t)(*line - '0');
            if (length > MAX_MESSAGE || length > capacity) return -2;
        }
        if (*line || !length) return -1;
    }
    if (!length) return -1;
    if (b->len - end < length) return 0;
    memcpy(out, b->data+end, length);
    consume(b,end+length);
    return (int)length;
}

static int reaped(struct child *c) {
    if (!c->pid) return 1;
    if (c->provider || c->ready_owner) {
        // A descendant can retain a worker socket even after its leader
        // exits. Stop this private group before the PID can be recycled.
        siginfo_t info = {0};
        int rc;
        do rc = waitid(P_PID, (id_t)c->pid, &info, WEXITED | WNOHANG | WNOWAIT);
        while (rc && errno == EINTR);
        if (rc) {
            if (errno == ECHILD) c->pid = 0;
            return -1;
        }
        if (!info.si_pid) return 0;
        kill(-c->pid, SIGKILL);
    }
    pid_t pid;
    do pid = waitpid(c->pid,&c->status,WNOHANG); while (pid < 0 && errno==EINTR);
    if (pid) c->pid=0;
    return pid < 0 ? -1 : pid > 0;
}

// During a modal wait the worker owes no output until it receives an
// answer. Even an incomplete header is unsolicited at this point.
int red_child_quiet(struct child *c) {
    if (!c || !c->server || c->eof || c->received.len) return 0;
    // A descendant can retain the socket after the provider exits.
    // Only a live provider can own a pending permission or tool reply.
    if (c->provider && reaped(c)) return 0;
    unsigned char byte;
    ssize_t n;
    do n = recv(c->output, &byte, 1, MSG_PEEK); while (n < 0 && errno == EINTR);
    return n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK);
}

// A ready callback can replace the initial buffer. A child holding a
// departed worker's pipes is not the owner. Keep tracking the process
// group through shutdown, even after a later malformed reply.
int red_child_alive(struct child *c) {
    if (!c || !c->server) return 0;
    c->ready_owner = 1;
    return !reaped(c);
}

int red_child_current(struct child *c) {
    return red_child_alive(c) && !c->pending.len && red_child_quiet(c);
}

int red_child_read(struct child *c, unsigned char *out, size_t capacity) {
    if (!c || !out || (c->provider && reaped(c)) || pump(c)) return -1;
    struct bytes *b = &c->received;
    size_t limit = c->server ? MAX_MESSAGE+MAX_HEADER : MAX_FORMAT;
    size_t budget = TICK_BYTES;
    while (budget) {
        if (c->server) {
            int rc = frame(b,out,capacity);
            if (rc) return rc;
        }
        if (c->eof) break;
        unsigned char scratch[16384];
        ssize_t n = read(c->output,scratch,sizeof scratch);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) return 0;
        if (n < 0) return -1;
        if (!n) { c->eof=1; break; }
        int rc = reserve(b,(size_t)n,limit + (c->server ? sizeof scratch : 0));
        if (rc) return rc;
        memcpy(b->data+b->len,scratch,(size_t)n);
        b->len += n;
        budget -= (size_t)n < budget ? (size_t)n : budget;
    }
    if (!c->eof) return 0;
    if (c->server) return b->len ? -1 : -4;
    int done = reaped(c);
    if (!done) return 0;
    if (done < 0 || !WIFEXITED(c->status) || WEXITSTATUS(c->status) || c->pending.len) return -3;
    if (b->len > capacity) return -2;
    if (!b->len) return -5;
    memcpy(out,b->data,b->len);
    return (int)b->len;
}

// The editor shares one absolute deadline across all of its plugins.
// Unrelated services keep their ordinary per-child shutdown behavior.
void red_child_shutdown_deadline(struct child *c, uint64_t deadline) {
    if (c && (!c->shutdown_deadline || deadline < c->shutdown_deadline))
        c->shutdown_deadline = deadline;
}

static int may_wait(const struct child *c) {
    return !c->shutdown_deadline || red_millis() < c->shutdown_deadline;
}

void red_child_stop(struct child *c) {
    if (!c) return;
    if (c->server && c->input >= 0) {
        for (int i = 0; i < 10 && c->pending.len && may_wait(c); i++) {
            if (pump(c)) break;
            if (c->pending.len) usleep(1000);
        }
    }
    if (c->input >= 0) close(c->input);
    close(c->output);
    // The child's process group is created above, never shared with Red.
    if (c->pid && !c->server) kill(-c->pid,SIGTERM);
    for (int i = 0; i < (c->server ? 24 : 4) && may_wait(c) && !reaped(c); i++)
        usleep(5000);
    if (c->pid) {
        kill(-c->pid,SIGKILL);
        while (waitpid(c->pid,NULL,0) < 0 && errno == EINTR) {}
    }
    free(c->pending.data);
    free(c->received.data);
    free(c);
}
