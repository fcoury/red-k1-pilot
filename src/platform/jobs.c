// Byte transport for explicitly granted line-oriented plugin tools.
// K1 owns the grant, event destinations, deadlines and total output budget.
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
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
    unsigned next, ending, status;
    size_t remaining;
    struct job_stream streams[2];
};

int red_output_channel(int ends[2]);

// The vector is the exact list authorized at startup. An empty argument
// occupies one NUL byte. Neither the executable nor argv uses a shell.
static struct plugin_job *start_job(const char *exe, const char *root, const char *args,
                                    size_t length, int status_dir) {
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
    char *local[] = {"PATH=/usr/bin:/bin", "LC_ALL=C", "GIT_OPTIONAL_LOCKS=0",
        "GIT_CONFIG_NOSYSTEM=1", "GIT_CONFIG_GLOBAL=/dev/null", "GIT_ATTR_NOSYSTEM=1",
        "GIT_ALLOW_PROTOCOL=", "GIT_TERMINAL_PROMPT=0", "GIT_PAGER=cat", NULL};
    job->status = status_dir >= 0;
    int failed = posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETPGROUP |
        POSIX_SPAWN_SETSIGDEF | POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_CLOEXEC_DEFAULT) ||
        posix_spawnattr_setpgroup(&attr, 0) ||
        posix_spawnattr_setsigdefault(&attr, &defaults) ||
        posix_spawnattr_setsigmask(&attr, &mask) ||
        posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0) ||
        posix_spawn_file_actions_adddup2(&actions, out[1], STDOUT_FILENO) ||
        posix_spawn_file_actions_adddup2(&actions, err[1], STDERR_FILENO) ||
        (job->status ? posix_spawn_file_actions_addfchdir_np(&actions, status_dir)
                     : posix_spawn_file_actions_addchdir_np(&actions, root)) ||
        posix_spawn(&job->pid, exe, &actions, &attr, argv, job->status ? local : env);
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

struct plugin_job *red_job_start(const char *exe, const char *root, const char *args, size_t length) {
    return start_job(exe, root, args, length, -1);
}

// The status grant owns both descriptors from startup until service teardown.
// A new tree at either path must never inherit the original grant.
struct status_root { int dir, git; };
static const int dir_flags = O_RDONLY | O_CLOEXEC | O_DIRECTORY | O_NOFOLLOW_ANY;

struct status_root *red_git_status_pin(const char *root) {
    if (!root || strncmp(root, "/private/tmp/", 13)) return NULL;
    int dir = open(root, dir_flags);
    if (dir < 0) return NULL;
    int git = openat(dir, ".git", dir_flags);
    struct status_root *pin = git < 0 ? NULL : malloc(sizeof *pin);
    if (pin) *pin = (struct status_root){dir, git};
    else {
        if (git >= 0) close(git);
        close(dir);
    }
    return pin;
}

void red_git_status_unpin(struct status_root *pin) {
    if (!pin) return;
    close(pin->git);
    close(pin->dir);
    free(pin);
}

// Git reads more than the index (including info/exclude, attributes and refs).
// Bound this walk to small local fixtures and fail closed on redirected metadata.
static int private_metadata(int fd, int depth, int *remaining) {
    if (!depth) return 0;
    int copy = openat(fd, ".", dir_flags);
    if (copy < 0) return 0;
    DIR *dir = fdopendir(copy);
    if (!dir) { close(copy); return 0; }
    int ok = 0;
    for (;;) {
        errno = 0;
        struct dirent *entry = readdir(dir);
        if (!entry) { ok = !errno; break; }
        const char *name = entry->d_name;
        if (!strcmp(name, ".") || !strcmp(name, "..")) continue;
        struct stat st;
        if (--*remaining < 0 || fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW) ||
            st.st_uid != geteuid() || (st.st_mode & 022)) break;
        if (S_ISREG(st.st_mode) && st.st_nlink == 1) continue;
        if (!S_ISDIR(st.st_mode)) break;
        int child = openat(fd, name, dir_flags);
        if (child < 0) break;
        int valid = private_metadata(child, depth-1, remaining);
        close(child);
        if (!valid) break;
    }
    closedir(dir);
    return ok;
}

// Never discover a parent repo, read filter configuration or allow alternate objects.
struct plugin_job *red_git_status_start(const char *root, const struct status_root *pin) {
    static const char args[] = "--no-pager\0--no-optional-locks\0--no-lazy-fetch\0"
        "--git-dir=.git\0--work-tree=.\0-c\0core.hooksPath=/dev/null\0-c\0core.fsmonitor=false\0"
        "status\0--porcelain=v2\0--branch\0--show-stash\0-z\0--untracked-files=all\0--ignore-submodules=all";
    if (!root || !pin) return NULL;
    int dir = pin->dir, git = pin->git, remaining = 4096;
    struct stat st, current;
    char path[PATH_MAX];
    if (fcntl(dir, F_GETPATH, path) || strcmp(path, root) ||
        fstat(dir, &st) || st.st_uid != geteuid() || (st.st_mode & 077) ||
        fstat(git, &st) || st.st_uid != geteuid() || (st.st_mode & 022) ||
        fstatat(dir, ".git", &current, AT_SYMLINK_NOFOLLOW) ||
        current.st_dev != st.st_dev || current.st_ino != st.st_ino ||
        !private_metadata(git, 16, &remaining)) return NULL;
    const char *absent[] = {"config", "config.worktree", "commondir", "gitdir", "modules",
                            "objects/info/alternates", "objects/info/http-alternates", NULL};
    for (size_t i = 0; absent[i]; i++)
        if (!fstatat(git, absent[i], &st, AT_SYMLINK_NOFOLLOW) || errno != ENOENT) return NULL;
    return start_job("/usr/bin/git", root, args, sizeof args, dir);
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
static int next_line(struct job_stream *s, unsigned char *out, size_t *remaining, int raw) {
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
            return !raw && s->used ? emit_line(s, out) : 0;
        }
        if ((size_t)n > *remaining) return -5;
        *remaining -= (size_t)n;
        if (raw) {
            if ((size_t)n > LINE_BYTES - s->used) return -5;
            memcpy(s->line + s->used, s->chunk, (size_t)n);
            s->used += (size_t)n;
            return 0;
        }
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
        int rc = next_line(&job->streams[index], out, &job->remaining, job->status);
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
    // Porcelain records contain NUL and may contain LF. Publish exactly once,
    // only after both pipes drained and the Git process succeeded.
    if (job->status) {
        struct job_stream *s = &job->streams[0];
        if (WEXITSTATUS(status) || job->streams[1].used || !s->used || s->line[s->used-1]) return -1;
        out[0] = 1;
        return emit_line(s, out);
    }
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
