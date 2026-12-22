// Byte transport for explicitly granted line-oriented plugin tools.
// K1 owns the grant, event destinations, deadlines and total output budget.
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

enum { LINE_BYTES = 256 * 1024, TOTAL_BYTES = 2 * 1024 * 1024,
       ARG_BYTES = 64 * 1024, ARG_COUNT = 64 };

struct job_stream {
    int fd, skipping;
    size_t begin, end, used;
    unsigned char chunk[16384], line[LINE_BYTES];
};

struct plugin_job {
    pid_t pid;
    unsigned next, ending;
    size_t remaining;
    struct job_stream streams[2];
};

int red_output_channel(int ends[2]);

// The vector is the exact list authorized at startup. An empty argument
// occupies one NUL byte. Neither the executable nor argv uses a shell.
struct plugin_job *red_job_start(const char *exe, const char *root, const char *args, size_t length) {
    struct stat st;
    if (!exe || *exe != '/' || !root || *root != '/' || (!args && length) ||
        length > ARG_BYTES || stat(exe, &st) || !S_ISREG(st.st_mode)) return NULL;
    char *argv[ARG_COUNT + 2] = {(char *)exe};
    size_t count = 0;
    while (length) {
        const char *end = memchr(args, 0, length);
        if (!end || count == ARG_COUNT) return NULL;
        argv[++count] = (char *)args;
        length -= (size_t)(end + 1 - args);
        args = end + 1;
    }

    struct plugin_job *job = calloc(1, sizeof *job);
    if (!job) return NULL;
    int out[2] = {-1, -1}, err[2] = {-1, -1};
    posix_spawn_file_actions_t actions;
    posix_spawnattr_t attr;
    if (red_output_channel(out) || red_output_channel(err) ||
        posix_spawn_file_actions_init(&actions)) goto fail;
    if (posix_spawnattr_init(&attr)) {
        posix_spawn_file_actions_destroy(&actions);
        goto fail;
    }
    sigset_t defaults, mask;
    sigemptyset(&defaults);
    sigaddset(&defaults, SIGPIPE);
    sigaddset(&defaults, SIGXFSZ);
    sigemptyset(&mask);
    char *env[] = {"PATH=/usr/bin:/bin", "LANG=en_US.UTF-8", NULL};
    int failed = posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETPGROUP |
        POSIX_SPAWN_SETSIGDEF | POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_CLOEXEC_DEFAULT) ||
        posix_spawnattr_setpgroup(&attr, 0) ||
        posix_spawnattr_setsigdefault(&attr, &defaults) ||
        posix_spawnattr_setsigmask(&attr, &mask) ||
        posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0) ||
        posix_spawn_file_actions_adddup2(&actions, out[1], STDOUT_FILENO) ||
        posix_spawn_file_actions_adddup2(&actions, err[1], STDERR_FILENO) ||
        posix_spawn_file_actions_addchdir_np(&actions, root) ||
        posix_spawn(&job->pid, exe, &actions, &attr, argv, env);
    posix_spawnattr_destroy(&attr);
    posix_spawn_file_actions_destroy(&actions);
    if (failed) goto fail;
    close(out[1]);
    close(err[1]);
    job->streams[0].fd = out[0];
    job->streams[1].fd = err[0];
    job->remaining = TOTAL_BYTES;
    return job;
fail:
    for (int i = 0; i < 2; i++) {
        if (out[i] >= 0) close(out[i]);
        if (err[i] >= 0) close(err[i]);
    }
    free(job);
    return NULL;
}

static int emit_line(struct job_stream *s, unsigned char *out) {
    size_t len = s->used;
    while (len && s->line[len - 1] == '\r') len--;
    memcpy(out + 1, s->line, len);
    s->used = 0;
    return (int)len + 1;
}

// At most one read per stream per poll. Report overflow once and discard
// through the next newline, preserving later lines in the same chunk.
static int next_line(struct job_stream *s, unsigned char *out, size_t *remaining) {
    if (s->fd < 0) return 0;
    if (s->begin == s->end) {
        // Charge raw bytes, including delimiters and discarded oversized
        // lines. At the exact limit read one byte to distinguish EOF.
        size_t count = *remaining < sizeof s->chunk ? *remaining : sizeof s->chunk;
        ssize_t n = read(s->fd, s->chunk, count ? count : 1);
        if (n < 0 && (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK)) return 0;
        if (n < 0) return -1;
        if (!n) {
            close(s->fd);
            s->fd = -1;
            return s->used ? emit_line(s, out) : 0;
        }
        if ((size_t)n > *remaining) return -5;
        *remaining -= (size_t)n;
        s->begin = 0;
        s->end = (size_t)n;
    }
    while (s->begin < s->end) {
        unsigned char byte = s->chunk[s->begin++];
        if (s->skipping) {
            if (byte == '\n') s->skipping = 0;
        } else if (s->used == LINE_BYTES) {
            s->skipping = byte != '\n';
            s->used = 0;
            return -2;
        } else if (byte == '\n') {
            return emit_line(s, out);
        } else {
            s->line[s->used++] = byte;
        }
    }
    return 0;
}

int red_job_next(struct plugin_job *job, unsigned char *out, size_t cap) {
    if (!job || job->pid <= 0 || !out || cap <= LINE_BYTES) return -1;
    // Keep the group leader waitable until the group is stopped. Checking
    // before EOF covers descendants holding either output pipe open.
    if (!job->ending) {
        siginfo_t info = {0};
        if (waitid(P_PID, (id_t)job->pid, &info, WEXITED | WNOHANG | WNOWAIT)) {
            if (errno == EINTR) return 0;
            if (errno == ECHILD) job->pid = 0;
            return -1;
        }
        if (info.si_pid == job->pid) {
            kill(-job->pid, SIGKILL);
            job->ending = 1;
        }
    }
    for (unsigned i = 0; i < 2; i++) {
        unsigned index = (job->next + i) % 2;
        int rc = next_line(&job->streams[index], out, &job->remaining);
        if (rc) {
            out[0] = (unsigned char)(index + 1);
            job->next = 1 - index;
            return rc;
        }
    }
    if (!job->ending || job->streams[0].fd >= 0 || job->streams[1].fd >= 0) return 0;
    int status;
    pid_t pid = waitpid(job->pid, &status, WNOHANG);
    if (!pid || (pid < 0 && errno == EINTR)) return 0;
    if (pid < 0) {
        if (errno == ECHILD) job->pid = 0;
        return -1;
    }
    job->pid = 0;
    if (!WIFEXITED(status)) return -4;
    out[0] = (unsigned char)WEXITSTATUS(status);
    return -3;
}

void red_job_kill(struct plugin_job *job) {
    if (job && job->pid > 0) kill(-job->pid, SIGKILL);
}

void red_job_close(struct plugin_job *job) {
    if (!job) return;
    red_job_kill(job);
    for (int i = 0; i < 2; i++) {
        if (job->streams[i].fd >= 0) close(job->streams[i].fd);
    }
    if (job->pid > 0) {
        while (waitpid(job->pid, NULL, 0) < 0 && errno == EINTR) {}
    }
    free(job);
}
