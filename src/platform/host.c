// POSIX port for the K1 executable. See phase7/abi.md for ownership and error codes.
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <copyfile.h>
#endif

enum { IO_ERROR = -1, MISSING = -2, LARGE = -3, SPECIAL = -4, LINK = -5,
       LOCKED = -6, DENIED = -7, CHANGED = -8, EXISTS = -9 };

static struct termios saved;
static int active, terminal_changed;
static volatile sig_atomic_t resized, stopped;

// Session snapshots use Unix seconds. Deadlines still use red_millis.
uint64_t red_epoch_seconds(void) {
    time_t now = time(NULL);
    return now < 0 ? 0 : (uint64_t)now;
}

int red_interrupted(void) {
    return stopped != 0;
}

static const int signals[] = { SIGWINCH, SIGINT, SIGHUP, SIGTERM, SIGQUIT, SIGPIPE, SIGXFSZ };
static struct sigaction previous[sizeof signals / sizeof *signals];

static void notify(int signo) {
    if (signo == SIGWINCH) resized = 1;
    else stopped = 1;
}

// Return terminal input immediately. Keep the signal handlers installed
// until the editor has retired the children that can still own callbacks.
int red_leave_terminal(void) {
    if (!terminal_changed) return 0;
    int result;
    do result = tcsetattr(STDIN_FILENO, TCSAFLUSH, &saved);
    while (result < 0 && errno == EINTR);
    if (!result) terminal_changed = 0;
    return result;
}

int red_leave(void) {
    if (!active) return 0;
    int result = red_leave_terminal();
    for (size_t i = 0; i < sizeof signals / sizeof *signals; ++i)
        sigaction(signals[i], &previous[i], NULL);
    active = 0;
    return result;
}

static void restore_at_exit(void) { red_leave(); }

int red_enter(void) {
    if (active || !isatty(STDOUT_FILENO) || tcgetattr(STDIN_FILENO, &saved)) return -1;
    struct termios raw = saved;
    cfmakeraw(&raw);
    raw.c_cc[VMIN] = 1;
    raw.c_cc[VTIME] = 0;
    stopped = resized = 0;
    struct sigaction action = {0};
    sigemptyset(&action.sa_mask);
    if (atexit(restore_at_exit)) return -1;
    for (size_t i = 0; i < sizeof signals / sizeof *signals; ++i) {
        // EPIPE and EFBIG must reach the normal write and cleanup paths.
        action.sa_handler = (signals[i] == SIGPIPE || signals[i] == SIGXFSZ) ? SIG_IGN : notify;
        if (sigaction(signals[i], &action, &previous[i])) {
            while (i > 0) {
                --i;
                sigaction(signals[i], &previous[i], NULL);
            }
            return -1;
        }
    }
    active = terminal_changed = 1;
    if (tcsetattr(STDIN_FILENO, TCSANOW, &raw)) {
        red_leave();
        return -1;
    }
    return 0;
}

int red_size(void) {
    struct winsize window = {0};
    if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &window) || window.ws_col > 32767) return 0;
    return (window.ws_col << 16) | window.ws_row;
}

int red_next(int timeout) {
    // Periodic checks also cover a signal arriving between the flag test and poll.
    struct pollfd input = { .fd = STDIN_FILENO, .events = POLLIN };
    for (;;) {
        if (stopped) return -3;
        if (resized) {
            resized = 0;
            return -2;
        }
        int tick = timeout < 0 || timeout > 100 ? 100 : timeout;
        int ready = poll(&input, 1, tick);
        if (ready < 0 && errno == EINTR) continue;
        if (ready < 0) return -4;
        if (!ready) {
            if (timeout < 0) continue;
            if ((timeout -= tick) <= 0) return -1;
            continue;
        }
        unsigned char byte;
        ssize_t n = read(STDIN_FILENO, &byte, 1);
        if (n == 1) return byte;
        if (!n) return -3;
        if (errno != EINTR) return -4;
    }
}

static int file_error(void) {
    switch (errno) {
        case ENOENT: return MISSING;
        case EPERM: case EACCES: case EROFS: return DENIED;
        case EEXIST: return EXISTS;
        case EISDIR: case ENOTDIR: return SPECIAL;
        case ELOOP: return LINK;
        case ENAMETOOLONG: return LARGE;
        default: return IO_ERROR;
    }
}

// Resolve the parent only. Resolving the leaf would defeat O_NOFOLLOW.
static int split_path(const char *path, char parent[PATH_MAX], const char **leaf) {
    if (!path || !*path) return IO_ERROR;
    const char *slash = strrchr(path, '/');
    *leaf = slash ? slash + 1 : path;
    if (!**leaf || !strcmp(*leaf, ".") || !strcmp(*leaf, "..")) return SPECIAL;
    size_t n = slash ? (size_t)(slash - path) : 0;
    if (n >= PATH_MAX || strlen(*leaf) > NAME_MAX) return LARGE;
    if (n) {
        memcpy(parent, path, n);
        parent[n] = 0;
    } else strcpy(parent, slash ? "/" : ".");
    return 0;
}

int red_path(const char *path, char *out, size_t capacity) {
    char parent[PATH_MAX], canonical[PATH_MAX];
    const char *leaf;
    int rc = split_path(path, parent, &leaf);
    if (rc) return rc;
    if (!realpath(parent, canonical)) return file_error();
    int n = snprintf(out, capacity, "%s%s%s", canonical, !strcmp(canonical, "/") ? "" : "/", leaf);
    if (n < 0 || (size_t)n >= capacity || n >= PATH_MAX) return LARGE;
    return n;
}

// Compare existing files by identity on the actual volume. Before a file
// exists, also fold ASCII case on case-insensitive volumes in the same dir.
int red_same(const char *a, const char *b) {
    if (!a || !b || !*a || !*b) return 0;
    if (!strcmp(a, b)) return 1;
    struct stat left, right;
    if (!lstat(a, &left) && !lstat(b, &right))
        return S_ISREG(left.st_mode) && S_ISREG(right.st_mode) &&
               left.st_dev == right.st_dev && left.st_ino == right.st_ino;
#ifdef _PC_CASE_SENSITIVE
    char x[PATH_MAX], y[PATH_MAX];
    const char *leaf_a, *leaf_b;
    if (!split_path(a, x, &leaf_a) && !split_path(b, y, &leaf_b) &&
        !strcmp(x, y) && !strcasecmp(leaf_a, leaf_b))
        return pathconf(x, _PC_CASE_SENSITIVE) == 0;
#endif
    return 0;
}

static int load_regular(int dir, const char *path, unsigned char *out, size_t capacity,
                        int flags, int private_file, uint64_t *identity) {
    if (identity) identity[0] = identity[1] = 0;
    int fd = openat(dir, path, O_RDONLY | O_CLOEXEC | O_NONBLOCK | O_NOCTTY | flags);
    if (fd < 0) return file_error();
    struct stat st;
    int rc = IO_ERROR;
    if (fstat(fd, &st)) goto done;
    if (!S_ISREG(st.st_mode)) { rc = SPECIAL; goto done; }
    if (private_file && (st.st_nlink != 1 || st.st_uid != geteuid() || (st.st_mode & 0077))) {
        rc = DENIED;
        goto done;
    }
    if ((uint64_t)st.st_size > capacity || st.st_size > INT_MAX) { rc = LARGE; goto done; }
    size_t used = 0;
    for (;;) {
        unsigned char extra;
        ssize_t n = used == capacity ? read(fd, &extra, 1) : read(fd, out + used, capacity - used);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) goto done;
        if (!n) {
            // Record the descriptor that supplied the bytes. Looking up
            // the name later could describe a replacement instead.
            if (identity) {
                identity[0] = (uint64_t)st.st_dev;
                identity[1] = (uint64_t)st.st_ino;
            }
            rc = (int)used;
            break;
        }
        if (used == capacity || (size_t)n > (size_t)INT_MAX - used) { rc = LARGE; break; }
        used += (size_t)n;
    }
done:
    close(fd);
    return rc;
}

int red_load(const char *path, unsigned char *out, size_t capacity) {
    return load_regular(AT_FDCWD, path, out, capacity, O_NOFOLLOW, 0, NULL);
}

#ifndef O_NOFOLLOW_ANY
// A single O_NOFOLLOW checks only the last component. On platforms
// without O_NOFOLLOW_ANY, hold each parent until its child is open.
static int open_resolved_directory(char *parent) {
    const int flags = O_DIRECTORY | O_RDONLY | O_CLOEXEC | O_NOFOLLOW;
    int dir = open(*parent == '/' ? "/" : ".", flags);
    if (dir < 0) return -1;
    char *part;
    while ((part = strsep(&parent, "/")) != NULL) {
        if (!*part || !strcmp(part, ".")) continue;
        if (!strcmp(part, "..")) {
            close(dir);
            errno = ELOOP;
            return -1;
        }
        int next = openat(dir, part, flags);
        int error = errno;
        close(dir);
        if (next < 0) {
            errno = error;
            return -1;
        }
        dir = next;
    }
    return dir;
}
#endif

// red_path already resolved the user's parent aliases. Never follow
// replacement links between resolution and the actual document read.
int red_load_resolved(const char *path, unsigned char *out, size_t capacity) {
    if (!path || *path != '/') return IO_ERROR;
#ifdef O_NOFOLLOW_ANY
    return load_regular(AT_FDCWD, path, out, capacity, O_NOFOLLOW_ANY, 0, NULL);
#else
    char parent[PATH_MAX];
    const char *leaf;
    int rc = split_path(path, parent, &leaf);
    if (rc) return rc;
    int dir = open_resolved_directory(parent);
    if (dir < 0) return file_error();
    rc = load_regular(dir, leaf, out, capacity, O_NOFOLLOW, 0, NULL);
    close(dir);
    return rc;
#endif
}

int red_load_private_tracked(const char *path, unsigned char *out, size_t capacity,
                             uint64_t *identity) {
    int flags = O_NOFOLLOW;
#ifdef O_NOFOLLOW_ANY
    flags = O_NOFOLLOW_ANY;
#endif
    return load_regular(AT_FDCWD, path, out, capacity, flags, 1, identity);
}

int red_load_private(const char *path, unsigned char *out, size_t capacity) {
    return red_load_private_tracked(path, out, capacity, NULL);
}

// The package walker holds the parent open and passes only a leaf.
int red_load_leaf(int parent, const char *leaf, unsigned char *out, size_t capacity) {
    return load_regular(parent, leaf, out, capacity, O_NOFOLLOW, 0, NULL);
}

// A config file is read once and never becomes a save destination.
int red_load_config_tracked(const char *path, unsigned char *out, size_t capacity,
                            uint64_t *identity) {
    return load_regular(AT_FDCWD, path, out, capacity, 0, 0, identity);
}

int red_load_config(const char *path, unsigned char *out, size_t capacity) {
    return red_load_config_tracked(path, out, capacity, NULL);
}

static int compare_bytes(int fd, const unsigned char *expected, size_t length) {
    unsigned char bytes[8192];
    size_t offset = 0;
    for (;;) {
        ssize_t n = pread(fd, bytes, sizeof bytes, (off_t)offset);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) return IO_ERROR;
        if (!n) return offset == length ? 0 : CHANGED;
        if ((size_t)n > length - offset || memcmp(expected + offset, bytes, (size_t)n)) return CHANGED;
        offset += (size_t)n;
    }
}

static int write_all(int fd, const unsigned char *data, size_t size) {
    while (size) {
        ssize_t n = write(fd, data, size);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return IO_ERROR;
        size -= (size_t)n;
        data += n;
    }
    return 0;
}

static int store_regular(const char *path, const unsigned char *bytes, size_t length,
                         const unsigned char *expected, size_t expected_length, int policy,
                         int private_file, uint64_t *identity) {
    if (policy < 0 || policy > 2 || (!bytes && length) || (!expected && expected_length))
        return IO_ERROR;
    char parent[PATH_MAX], temporary[64];
    const char *leaf;
    int rc = split_path(path, parent, &leaf);
    if (rc) return rc;
    // red_path resolves the parent on open. A replacement symlink at any
    // depth must never redirect a later write to a different directory.
#ifdef O_NOFOLLOW_ANY
    int dir = open(parent, O_DIRECTORY | O_RDONLY | O_CLOEXEC | O_NOFOLLOW_ANY);
#else
    int dir = open_resolved_directory(parent);
#endif
    if (dir < 0) return file_error();
    int source = -1, staged = -1, created = 0;
    struct stat original, current, replacement;
    int present = fstatat(dir, leaf, &original, AT_SYMLINK_NOFOLLOW) == 0;
    if (!present && errno != ENOENT) { rc = file_error(); goto done; }
    if (present && policy == 0) { rc = EXISTS; goto done; }
    if (!present && policy == 1) { rc = CHANGED; goto done; }
    if (present) {
        // Tracked private writes replace the scanner's exclusion identity.
        // A byte-identical copy cannot stand in for a renamed state file.
        if (private_file && policy == 1 && identity &&
            (identity[0] != (uint64_t)original.st_dev || identity[1] != (uint64_t)original.st_ino)) {
            rc = CHANGED;
            goto done;
        }
        if (S_ISLNK(original.st_mode) || original.st_nlink > 1) { rc = LINK; goto done; }
        if (!S_ISREG(original.st_mode)) { rc = SPECIAL; goto done; }
        if (private_file && (original.st_mode & 0077)) { rc = DENIED; goto done; }
        if (!(original.st_mode & 0222) || original.st_uid != geteuid()) { rc = DENIED; goto done; }
        source = openat(dir, leaf, O_RDWR | O_CLOEXEC | O_NONBLOCK | O_NOFOLLOW);
        if (source < 0) { rc = file_error(); goto done; }
        if (flock(source, LOCK_EX | LOCK_NB)) { rc = LOCKED; goto done; }
        if (fstat(source, &current) || original.st_dev != current.st_dev ||
            original.st_ino != current.st_ino || current.st_nlink != 1) { rc = CHANGED; goto done; }
        if (policy == 1 && (rc = compare_bytes(source, expected, expected_length))) goto done;
    }

    // Stage alongside the target. No failure while writing or syncing can
    // truncate the original. Only unlink the scratch name this call created.
    snprintf(temporary, sizeof temporary, ".red-k1-%08x%08x", arc4random(), arc4random());
    staged = openat(dir, temporary, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC,
                    present || private_file ? 0600 : 0666);
    if (staged < 0) { rc = file_error(); goto done; }
    created = 1;
    if ((rc = write_all(staged, bytes, length))) goto done;
    if (present) {
        if (fchown(staged, original.st_uid, original.st_gid) || fchmod(staged, original.st_mode & 0777)) {
            rc = DENIED;
            goto done;
        }
#ifdef __APPLE__
        if (fcopyfile(source, staged, NULL, COPYFILE_ACL | COPYFILE_XATTR)) {
            rc = file_error();
            goto done;
        }
#endif
    }
    if (fsync(staged)) { rc = file_error(); goto done; }
    if (identity && fstat(staged, &replacement)) { rc = file_error(); goto done; }
    if (close(staged)) { staged = -1; rc = IO_ERROR; goto done; }
    staged = -1;
    if (present) {
        if (policy == 1 && (rc = compare_bytes(source, expected, expected_length))) goto done;
        if (fstatat(dir, leaf, &current, AT_SYMLINK_NOFOLLOW) || current.st_dev != original.st_dev ||
            current.st_ino != original.st_ino || current.st_nlink != 1 ||
            current.st_mode != original.st_mode || current.st_uid != original.st_uid ||
            current.st_gid != original.st_gid) { rc = CHANGED; goto done; }
        if (private_file && stopped) { rc = IO_ERROR; goto done; }
        if (renameat(dir, temporary, dir, leaf)) { rc = file_error(); goto done; }
        created = 0;
    } else {
        if (private_file && stopped) { rc = IO_ERROR; goto done; }
        if (linkat(dir, temporary, dir, leaf, 0)) { rc = file_error(); goto done; }
    }
    // Keep the previous exclusion on failure. The descriptor, not the
    // destination name, identifies the newly published private state.
    if (identity) {
        identity[0] = (uint64_t)replacement.st_dev;
        identity[1] = (uint64_t)replacement.st_ino;
    }
    rc = 0;
done:
    if (staged >= 0) close(staged);
    if (created) unlinkat(dir, temporary, 0);
    if (source >= 0) close(source);
    close(dir);
    return rc;
}

int red_store(const char *path, const unsigned char *bytes, size_t length,
              const unsigned char *expected, size_t expected_length, int policy) {
    return store_regular(path, bytes, length, expected, expected_length, policy, 0, NULL);
}

// For replacement, identity names the loaded file on entry. On success
// it receives the committed inode. The untracked API passes NULL.
int red_store_private_tracked(const char *path, const unsigned char *bytes, size_t length,
                              const unsigned char *expected, size_t expected_length, int policy,
                              uint64_t *identity) {
    if (policy != 0 && policy != 1) return IO_ERROR;
    return store_regular(path, bytes, length, expected, expected_length, policy, 1, identity);
}

int red_store_private(const char *path, const unsigned char *bytes, size_t length,
                      const unsigned char *expected, size_t expected_length, int policy) {
    return red_store_private_tracked(path, bytes, length, expected, expected_length, policy, NULL);
}
