// Physical, bounded directory traversal for the K1 literal matcher.
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <fnmatch.h>
#include <fts.h>
#include <limits.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __APPLE__
#include <CommonCrypto/CommonDigest.h>
#endif

enum { MAX_RULES = 1024, MAX_PATTERN = 1024, MAX_DEPTH = 64 };

struct walk {
    FTS *tree;
    char root[PATH_MAX];
    int include_hidden;
    int project;
    int include_ignored;
    char *rules[MAX_RULES];
    unsigned char priority[MAX_RULES];
    size_t base[MAX_RULES];
    size_t count;
};

int red_root(const char *name, char *out, size_t capacity) {
    char path[PATH_MAX];
    struct stat st;
    if (!name || !*name || !realpath(name, path) || stat(path, &st) || !S_ISDIR(st.st_mode))
        return -1;
    size_t n = strlen(path);
    if (n >= capacity) return -1;
    memcpy(out, path, n + 1);
    return (int)n;
}

static int compare_names(const FTSENT **a, const FTSENT **b) {
    return strcmp((*a)->fts_name, (*b)->fts_name);
}

void red_walk_close(struct walk *walk) {
    if (!walk) return;
    if (walk->tree) fts_close(walk->tree);
    for (size_t i = 0; i < walk->count; i++) free(walk->rules[i]);
    free(walk);
}

// Accept a documented subset of root ignore files. Never follow an
// ignore-file symlink or open a named pipe for a blocking read.
static int read_rules(struct walk *walk, int dir, const char *name) {
    int fd = openat(dir, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return errno == ENOENT || errno == ELOOP ? 0 : -1;
    struct stat st;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size > 65536) {
        close(fd);
        return -1;
    }
    FILE *file = fdopen(fd, "r");
    if (!file) { close(fd); return -1; }
    char line[MAX_PATTERN + 2];
    int result = 0, first = 1;
    unsigned char priority = !strcmp(name, ".rgignore") ? 3 : !strcmp(name, ".ignore") ? 2 :
                             !strcmp(name, ".gitignore") ? 1 : 0;
    while (fgets(line, sizeof line, file)) {
        if (walk->project && first && !strncmp(line, "\xef\xbb\xbf", 3))
            memmove(line, line + 3, strlen(line + 3) + 1);
        first = 0;
        size_t n = strcspn(line, "\r\n");
        if (n > MAX_PATTERN) { result = -1; break; }
        // Unescaped trailing spaces are padding. Leave an escaped space
        // and its backslash intact for fnmatch.
        while (n && line[n - 1] == ' ') {
            size_t i = n - 1;
            while (i && line[i - 1] == '\\') i--;
            if ((n - 1 - i) % 2) break;
            n--;
        }
        line[n] = '\0';
        if (!n || *line == '#') continue;
        if (walk->count == MAX_RULES) { result = -1; break; }
        char *copy = strdup(line);
        if (!copy) { result = -1; break; }
        walk->priority[walk->count] = priority;
        walk->rules[walk->count++] = copy;
    }
    if (ferror(file)) result = -1;
    fclose(file);
    return result;
}

struct walk *red_walk_open(const char *root) {
    struct walk *walk = calloc(1, sizeof *walk);
    if (!walk) return NULL;
    if (red_root(root, walk->root, sizeof walk->root) <= 0) goto fail;
    int dir = open(walk->root, O_DIRECTORY | O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (dir < 0) goto fail;
    int failed = read_rules(walk, dir, ".gitignore") || read_rules(walk, dir, ".ignore")
                 || read_rules(walk, dir, ".rgignore");
    close(dir);
    if (failed) goto fail;
    char *paths[] = {walk->root, NULL};
    walk->tree = fts_open(paths, FTS_PHYSICAL | FTS_NOCHDIR, compare_names);
    if (walk->tree) return walk;
fail:
    red_walk_close(walk);
    return NULL;
}

// fnmatch's FNM_PATHNAME does not let ** consume directory separators.
// Match whole path components, retrying from the most recent globstar.
static int matches_rule(const char *pattern, const char *path) {
    if (!strstr(pattern, "**/") && !strstr(pattern, "/**"))
        return !fnmatch(pattern, path, FNM_PATHNAME);
    const char *retry = NULL, *next = NULL;
    while (*path) {
        if (!strncmp(pattern, "**/", 3)) {
            pattern += 3;
            retry = pattern;
            next = path;
            continue;
        }
        if (!strcmp(pattern, "**")) return 1;
        size_t n = strcspn(pattern, "/"), m = strcspn(path, "/");
        char glob[MAX_PATTERN + 1], part[PATH_MAX];
        if (n > MAX_PATTERN || m >= PATH_MAX) return 0;
        memcpy(glob, pattern, n);
        glob[n] = 0;
        memcpy(part, path, m);
        part[m] = 0;
        if (pattern[n] == path[m] && !fnmatch(glob, part, 0)) {
            if (!pattern[n]) return 1;
            pattern += n + 1;
            path += m + 1;
        } else {
            if (!retry || !(next = strchr(next, '/'))) return 0;
            path = ++next;
            pattern = retry;
        }
    }
    return 0;
}

// Hidden mode belongs exclusively to a project scan. Neither directory
// traversal nor a later checked open may enter a metadata directory.
static int excluded_name(const struct walk *walk, const char *name) {
    return *name == '.' && (!walk->include_hidden || !strcmp(name, ".") ||
        !strcmp(name, "..") || !strcasecmp(name, ".git") || !strcasecmp(name, ".bare"));
}

static int ignored(struct walk *walk, const char *path, const char *name, int directory) {
    if (excluded_name(walk, name)) return 1;
    // Project searches follow the Rust walker's source precedence.
    // Only rules from the same source use the last (deepest) match.
    int ignore = 0, priority = 0;
    for (size_t i = 0; i < walk->count; i++) {
        if (walk->project && walk->priority[i] < priority) continue;
        const char *rule = walk->rules[i];
        int negate = *rule == '!';
        rule += negate;
        int rooted = *rule == '/';
        rule += rooted;
        size_t n = strlen(rule);
        if (!n) continue;
        char pattern[MAX_PATTERN + 1];
        if (rule[n-1] == '/') {
            if (!directory) continue;
            memcpy(pattern, rule, n-1);
            pattern[n-1] = '\0';
            rule = pattern;
        }
        const char *target = rooted || strchr(rule, '/') ? path + walk->base[i] : name;
        if (matches_rule(rule, target)) {
            ignore = !negate;
            priority = walk->priority[i];
        }
    }
    return ignore;
}

// Agent and startup restore grants share the same direct-child and ignore
// rules. A restore keeps the checked parent open through the actual read.
static int allowed_workspace_file(const char *root, const char *name, int writing,
                                  int *parent, struct stat *identity) {
    if (!root || *root != '/' || !name || !*name || *name == '.' ||
        strlen(name) > NAME_MAX || strpbrk(name, "/\\\r\n")) return 0;
    char lower[NAME_MAX + 1];
    size_t i = 0;
    for (; name[i]; i++) {
        unsigned char c = (unsigned char)name[i];
        if (c < 32 || c == 127) return 0;
        lower[i] = (char)((c >= 'A' && c <= 'Z') ? c + ('a' - 'A') : c);
    }
    lower[i] = 0;
    if ((writing || parent) && !strcmp(lower, "red.toml")) return 0;
    const char *ext = strrchr(lower, '.');
    if (strstr(lower,"secret") || strstr(lower,"credential") ||
        !strcmp(lower,"id_rsa") || !strcmp(lower,"id_ed25519") ||
        (ext && (!strcmp(ext,".key") || !strcmp(ext,".pem") ||
                 !strcmp(ext,".p12") || !strcmp(ext,".pfx")))) return 0;
    int flags = O_RDONLY | O_DIRECTORY | O_CLOEXEC;
#ifdef O_NOFOLLOW_ANY
    flags |= O_NOFOLLOW_ANY;
#else
    flags |= O_NOFOLLOW;
#endif
    int fd = open(root, flags);
    if (fd < 0) return 0;
    struct walk *rules = calloc(1, sizeof *rules);
    struct stat st;
    int exists = !fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW);
    if (!exists && parent && errno == ENOENT) *parent = -2;
    int allowed = rules && exists &&
        S_ISREG(st.st_mode) && st.st_nlink == 1 &&
        (!writing || (st.st_uid == geteuid() && (st.st_mode & 0222) &&
                      !faccessat(fd, name, W_OK, AT_EACCESS) &&
                      !faccessat(fd, ".", W_OK, AT_EACCESS))) &&
        !read_rules(rules, fd, ".gitignore") && !read_rules(rules, fd, ".ignore") &&
        !read_rules(rules, fd, ".rgignore") && !ignored(rules, name, name, 0);
    if (allowed) {
        int git = openat(fd, ".git", flags);
        if (git >= 0) {
            int info = openat(git, "info", flags);
            if (info >= 0) {
                allowed = !read_rules(rules, info, "exclude") && !ignored(rules, name, name, 0);
                close(info);
            }
            close(git);
        }
    }
    red_walk_close(rules);
    if (allowed && parent) {
        *parent = fd;
        *identity = st;
        return 1;
    }
    close(fd);
    return allowed;
}

int red_agent_file(const char *root, const char *name) {
    return allowed_workspace_file(root, name, 0, NULL, NULL);
}

// Preflight only. The editor still uses the checked file writer and
// compares the approved preimage at save time.
int red_agent_writable(const char *root, const char *name) {
    return allowed_workspace_file(root, name, 1, NULL, NULL);
}

// Only the trusted configuration and state paths come from startup.
// Settings may be a symlink, so compare their target with the open file.
static int protected_file(const char *path, const uint64_t *loaded, const struct stat *file) {
    if (!path || !loaded) return 1;
    if (loaded[0] == (uint64_t)file->st_dev && loaded[1] == (uint64_t)file->st_ino) return 1;
    if (!*path) return 0;
    struct stat target;
    if (stat(path, &target)) return errno != ENOENT && errno != ENOTDIR;
    return file->st_dev == target.st_dev && file->st_ino == target.st_ino;
}

// A saved path must never create a file or follow an alias. Check the
// opened descriptor, not just the path that was validated by the caller.
int red_restore_read(const char *root, const char *name,
                     const char *config_path, const char *state_path,
                     unsigned char *out, size_t cap,
                     const uint64_t *config_id, const uint64_t *state_id) {
    struct stat expected, cwd, directory, file, last;
    int parent = -1, fd = -1, rc = -1;
    if (!out || cap > 512 * 1024 || !root || !name) return -1;
    if (!allowed_workspace_file(root, name, 0, &parent, &expected)) return parent;
    if (fstat(parent, &directory) || stat(".", &cwd) ||
        cwd.st_dev != directory.st_dev || cwd.st_ino != directory.st_ino) goto done;
    fd = openat(parent, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK | O_NOCTTY);
    if (fd < 0 || fstat(fd, &file) || !S_ISREG(file.st_mode) || file.st_nlink != 1 ||
        !(file.st_mode & 0444) || file.st_dev != expected.st_dev ||
        file.st_ino != expected.st_ino || protected_file(config_path, config_id, &file) ||
        protected_file(state_path, state_id, &file)) goto done;
#ifdef F_GETPATH
    // On a case-insensitive volume an alternate spelling can bypass a
    // case-sensitive ignore rule. Accept only the directory entry's name.
    char resolved[PATH_MAX];
    if (fcntl(fd, F_GETPATH, resolved) < 0) goto done;
    const char *leaf = strrchr(resolved, '/');
    if (!leaf || strcmp(leaf + 1, name)) goto done;
#endif
    if (file.st_size < 0 || (size_t)file.st_size > cap) { rc = -3; goto done; }
    size_t used = 0;
    while (used < (size_t)file.st_size) {
        ssize_t n = read(fd, out + used, (size_t)file.st_size - used);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0 || memchr(out + used, 0, (size_t)n)) goto done;
        used += (size_t)n;
    }
    if (fstatat(parent, name, &last, AT_SYMLINK_NOFOLLOW) ||
        last.st_dev != file.st_dev || last.st_ino != file.st_ino ||
        last.st_size != file.st_size || last.st_nlink != 1) goto done;
    rc = (int)used;
done:
    if (fd >= 0) close(fd);
    close(parent);
    return rc;
}

int red_walk_next(struct walk *walk, char *out, size_t capacity) {
    if (!walk) return -1;
    const size_t prefix = strlen(walk->root);
    for (int i = 0; i < 64; i++) {
        errno = 0;
        FTSENT *entry = fts_read(walk->tree);
        if (!entry) return errno ? -1 : 0;
        if (entry->fts_info == FTS_ERR) return -1;
        if (!entry->fts_level || (entry->fts_info != FTS_F && entry->fts_info != FTS_D))
            continue;
        const char *path = entry->fts_path + prefix;
        if (*path == '/') path++;
        if (ignored(walk, path, entry->fts_name, entry->fts_info == FTS_D) ||
            entry->fts_level >= MAX_DEPTH) {
            if (entry->fts_info == FTS_D) fts_set(walk->tree, entry, FTS_SKIP);
            continue;
        }
        if (entry->fts_info != FTS_F || entry->fts_statp->st_size > 512 * 1024) continue;
        size_t n = strlen(path);
        if (!n || n >= capacity) continue;
        memcpy(out, path, n+1);
        return (int)n;
    }
    return -2;
}

// Unlike the editor's own :grep, a plugin query must not re-resolve a
// previously checked path. Keep each ancestor open until its children
// are consumed and read only the entry returned by the last scan step.
struct scan_level { DIR *dir; size_t length, rule_start; };
struct plugin_scan {
    struct walk *rules;
    struct scan_level levels[MAX_DEPTH];
    int recursive, depth, readable, listing_error, stamped_read;
    size_t base;
    uint64_t private_device, private_inode;
    uint64_t config_id[2];
    char config_path[PATH_MAX], state_path[PATH_MAX];
    struct stat last;
    char path[PATH_MAX];
};

void red_scan_close(struct plugin_scan *s) {
    if (!s) return;
    while (s->depth) closedir(s->levels[--s->depth].dir);
    red_walk_close(s->rules);
    free(s);
}

static const int scan_flags = O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC;

static int git_excludes(struct walk *rules, int fd) {
    int git = openat(fd, ".git", scan_flags);
    if (git < 0) return 0;
    int info = openat(git, "info", scan_flags);
    close(git);
    if (info < 0) return 0;
    int failed = read_rules(rules, info, "exclude");
    close(info);
    return failed;
}

// Rules are relative to their directory and expire on ascent. Read them
// through the directory descriptor that will supply the actual entries.
static int scan_rules(struct walk *rules, int fd, size_t base) {
    // Only the ignore files are optional. Entry and descriptor checks still
    // run for every path, including on a later checked open.
    if (rules->include_ignored) return 0;
    size_t start = rules->count;
    if ((!base || rules->project) && git_excludes(rules, fd)) return -1;
    if (read_rules(rules, fd, ".gitignore") || read_rules(rules, fd, ".ignore") ||
        read_rules(rules, fd, ".rgignore")) return -1;
    for (size_t i = start; i < rules->count; i++) rules->base[i] = base;
    return 0;
}

static int push_level(struct plugin_scan *s, int fd, size_t n) {
    size_t start = s->rules->count;
    if (s->depth && scan_rules(s->rules, fd, n)) { close(fd); return -1; }
    DIR *dir = fdopendir(fd);
    if (!dir) { close(fd); return -1; }
    s->levels[s->depth++] = (struct scan_level){dir, n, start};
    return 0;
}

// Open the resolved root without following a replacement in any ancestor.
static int scan_root(const char *root) {
#ifdef O_NOFOLLOW_ANY
    return open(root, O_DIRECTORY | O_RDONLY | O_NOFOLLOW_ANY | O_CLOEXEC);
#else
    return open(root, scan_flags);
#endif
}

int red_scan_root_id(const char *root, uint64_t id[2]) {
    if (!root || *root != '/' || !id) return 0;
    int fd = scan_root(root);
    if (fd < 0) return 0;
    struct stat st;
    int ok = fstat(fd, &st) == 0;
    close(fd);
    if (!ok) return 0;
    id[0] = (uint64_t)st.st_dev;
    id[1] = (uint64_t)st.st_ino;
    return 1;
}

static struct plugin_scan *scan_open(const char *root, const char *relative,
                                     int recursive, int project, int include_ignored,
                                     const uint64_t *expected) {
    if (!root || *root != '/' || !relative || !*relative ||
        strlen(relative) >= PATH_MAX - 1) return NULL;
    struct plugin_scan *s = calloc(1, sizeof *s);
    if (!s) return NULL;
    s->rules = calloc(1, sizeof *s->rules);
    s->recursive = recursive;
    int fd = scan_root(root);
    if (fd < 0 || !s->rules) goto fail;
    if (expected) {
        struct stat st;
        if (fstat(fd, &st) || (uint64_t)st.st_dev != expected[0] ||
            (uint64_t)st.st_ino != expected[1]) goto fail;
    }
    s->rules->project = project;
    s->rules->include_ignored = include_ignored;
    if (scan_rules(s->rules, fd, 0)) goto fail;
    if (strcmp(relative, ".")) {
        char copy[PATH_MAX];
        strcpy(copy, relative);
        char *rest = copy;
        while (rest) {
            char *part = strsep(&rest, "/");
            if (!*part || *part == '.') goto fail;
            strcat(s->path, part);
            if (ignored(s->rules, s->path, part, 1)) goto fail;
            int next = openat(fd, part, scan_flags);
            if (next < 0) {
                // Expose ordinary listing errors only for allowed paths.
                // Never follow a symlink to classify its target.
                struct stat st;
                if (recursive) goto fail;
                if (fstatat(fd, part, &st, AT_SYMLINK_NOFOLLOW)) {
                    if (errno != ENOENT) goto fail;
                    s->listing_error = -4;
                } else if (!rest && S_ISREG(st.st_mode) && st.st_nlink == 1) {
                    s->listing_error = -3;
                    s->last = st;
                } else goto fail;
                close(fd);
                return s;
            }
            close(fd);
            fd = next;
            strcat(s->path, "/");
            if (scan_rules(s->rules, fd, strlen(s->path))) goto fail;
        }
    }
    s->base = strlen(s->path);
    if (push_level(s, fd, s->base)) { red_scan_close(s); return NULL; }
    return s;
fail:
    if (fd >= 0) close(fd);
    red_scan_close(s);
    return NULL;
}

struct plugin_scan *red_scan_open(const char *root, const char *relative, int recursive) {
    return scan_open(root, relative, recursive, 0, 0, NULL);
}

struct plugin_scan *red_scan_open_bound(const char *root, const char *relative, int recursive,
        const uint64_t *expected, const char *config_path, const uint64_t *config_id) {
    if (!expected || !config_path || !config_id || strlen(config_path) >= PATH_MAX) return NULL;
    struct plugin_scan *s = scan_open(root, relative, recursive, 0, 0, expected);
    if (!s) return NULL;
    strcpy(s->config_path, config_path);
    memcpy(s->config_id, config_id, sizeof s->config_id);
    return s;
}

void red_scan_exclude(struct plugin_scan *s, uint64_t device, uint64_t inode) {
    s->private_device = device;
    s->private_inode = inode;
}

// No grant changes the general scan API. A project scan starts at the
// resolved root and owns both protected path names until red_scan_close.
struct plugin_scan *red_project_scan_with_filters(
        const char *root, int hidden, const char *state_path, const uint64_t *state_id,
        const char *config_path, const uint64_t *config_id, int include_ignored) {
    if (!root || !state_path || !state_id || !config_path || !config_id ||
        (include_ignored != 0 && include_ignored != 1) ||
        (hidden != 0 && hidden != 1) || strlen(root) >= PATH_MAX ||
        strlen(state_path) >= PATH_MAX || strlen(config_path) >= PATH_MAX) return NULL;
    struct plugin_scan *s = scan_open(root, ".", 1, 1, include_ignored, NULL);
    if (!s) return NULL;
    s->rules->include_hidden = hidden;
    strcpy(s->rules->root, root);
    strcpy(s->state_path, state_path);
    strcpy(s->config_path, config_path);
    red_scan_exclude(s, state_id[0], state_id[1]);
    memcpy(s->config_id, config_id, sizeof s->config_id);
    return s;
}

struct plugin_scan *red_project_scan(const char *root, int hidden,
                                     const char *state_path, const uint64_t *state_id,
                                     const char *config_path, const uint64_t *config_id) {
    return red_project_scan_with_filters(root, hidden, state_path, state_id, config_path, config_id, 0);
}

static int private_entry(const struct plugin_scan *s, const struct stat *st) {
    const uint64_t state_id[] = {s->private_device, s->private_inode};
    return protected_file(s->state_path, state_id, st) ||
           protected_file(s->config_path, s->config_id, st);
}

int red_scan_next(struct plugin_scan *s, unsigned char *out, size_t capacity) {
    if (!s || !out) return -1;
    s->stamped_read = 0;
    if (s->listing_error == -3 && private_entry(s, &s->last)) return -1;
    if (s->listing_error) return s->listing_error;
    s->readable = 0;
    for (int i = 0; i < 64; i++) {
        if (!s->depth) return 0;
        struct scan_level level = s->levels[s->depth - 1];
        errno = 0;
        struct dirent *entry = readdir(level.dir);
        if (!entry) {
            if (errno) return -1;
            closedir(level.dir);
            while (s->rules->count > level.rule_start)
                free(s->rules->rules[--s->rules->count]);
            s->depth--;
            continue;
        }
        const char *name = entry->d_name;
        if (excluded_name(s->rules, name) || strpbrk(name, "\r\n")) continue;
        int parent = dirfd(level.dir);
        struct stat st;
        if (fstatat(parent, name, &st, AT_SYMLINK_NOFOLLOW)) continue;
        int directory = S_ISDIR(st.st_mode);
        if (!directory && (!S_ISREG(st.st_mode) || st.st_nlink != 1 || private_entry(s, &st))) continue;
        size_t len = level.length + strlen(name);
        if (len + 1 >= sizeof s->path || len - s->base + 1 > capacity) continue;
        strcpy(s->path + level.length, name);
        if (ignored(s->rules, s->path, name, directory)) continue;
        if (directory && s->recursive && s->depth < MAX_DEPTH) {
            int child = openat(parent, name, scan_flags);
            if (child < 0) continue;
            if (push_level(s, child, len + 1)) return -1;
            s->path[len] = '/';
        }
        s->last = st;
        s->readable = !directory;
        out[0] = directory ? 2 : 1;
        memcpy(out + 1, s->path + s->base, len - s->base);
        return (int)(1 + len - s->base);
    }
    return -2;
}

static int scan_read(struct plugin_scan *s, unsigned char *out, size_t capacity,
                     const char *expected_path) {
    if (!s || !s->readable || !out || capacity > 512 * 1024) return -1;
    s->readable = 0;
    struct scan_level level = s->levels[s->depth - 1];
    int fd = openat(dirfd(level.dir), s->path + level.length,
                    O_RDONLY | O_NONBLOCK | O_NOCTTY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return -1;
    struct stat st;
    int result = -1;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_nlink == 1 && !private_entry(s, &st) &&
        s->last.st_dev == st.st_dev && s->last.st_ino == st.st_ino &&
        (uint64_t)st.st_size <= capacity) {
        size_t used = 0;
        while (used < capacity) {
            ssize_t n = read(fd, out + used, capacity - used);
            if (n < 0 && errno == EINTR) continue;
            if (n < 0) goto done;
            if (!n) break;
            used += (size_t)n;
        }
        unsigned char extra;
        if (read(fd, &extra, 1) != 0) goto done;
        if (expected_path) {
#ifdef F_GETPATH
            // A case-folding volume may resolve an obsolete spelling to a
            // renamed entry. Ask the descriptor that supplied the bytes.
            char resolved[PATH_MAX];
            if (fcntl(fd, F_GETPATH, resolved) < 0 || strcmp(resolved, expected_path)) goto done;
#else
            goto done;
#endif
            struct stat current;
            if (fstatat(dirfd(level.dir), s->path + level.length, &current, AT_SYMLINK_NOFOLLOW)
                || current.st_dev != st.st_dev || current.st_ino != st.st_ino
                || current.st_nlink != 1 || (uint64_t)current.st_size != used) goto done;
        }
        result = (int)used;
        s->stamped_read = 1;
    }
done:
    close(fd);
    return result;
}

int red_scan_read(struct plugin_scan *s, unsigned char *out, size_t capacity) {
    if (s && s->rules->root[0]) {
        char path[PATH_MAX];
        const char *root = s->rules->root;
        int n = snprintf(path, sizeof path, "%s%s%s", root, !strcmp(root, "/") ? "" : "/", s->path);
        if (n <= 0 || (size_t)n >= sizeof path) return -1;
        return scan_read(s, out, capacity, path);
    }
    return scan_read(s, out, capacity, NULL);
}

// The picker keeps one opaque value per matching file. Include all
// directory identities so a moved subtree cannot substitute
// a different traversal even when the same leaf inode is put back.
int red_scan_stamp(struct plugin_scan *s, const unsigned char *bytes, size_t length,
                   unsigned char *stamp) {
    if (!s || !s->stamped_read || !stamp || !bytes || length > 512 * 1024 ||
        (uint64_t)s->last.st_size != length || !s->depth) return 0;
#ifdef __APPLE__
    CC_SHA256_CTX hash;
    if (!CC_SHA256_Init(&hash)) return 0;
    // Keep the original stamp for ordinary scans. A privileged result
    // must be reopened with exactly the same visibility, even if that
    // particular file would also be readable under a different policy.
    if (s->rules->include_hidden || s->rules->include_ignored) {
        const unsigned char visibility[] = {
            (unsigned char)s->rules->include_hidden, (unsigned char)s->rules->include_ignored
        };
        if (!CC_SHA256_Update(&hash, visibility, sizeof visibility)) return 0;
    }
    for (int i = 0; i <= s->depth; i++) {
        struct stat st = s->last;
        if (i < s->depth && fstat(dirfd(s->levels[i].dir), &st)) return 0;
        const uint64_t id[] = {(uint64_t)st.st_dev, (uint64_t)st.st_ino,
                               (uint64_t)st.st_birthtimespec.tv_sec,
                               (uint64_t)st.st_birthtimespec.tv_nsec};
        if (!CC_SHA256_Update(&hash, id, sizeof id)) return 0;
    }
    const uint64_t size = length;
    return CC_SHA256_Update(&hash, s->path, (CC_LONG)strlen(s->path) + 1) &&
           CC_SHA256_Update(&hash, &size, sizeof size) &&
           CC_SHA256_Update(&hash, bytes, (CC_LONG)length) && CC_SHA256_Final(stamp, &hash);
#else
    return 0;
#endif
}

// Reapply the scanner's visibility policy to just the host-selected path.
// Keep ancestor descriptors until the bytes and their provenance agree.
int red_project_read_with_filters(const char *root, const char *relative, const unsigned char *stamp,
                                  const char *state_path, const uint64_t *state_id,
                                  const char *config_path, const uint64_t *config_id,
                                  unsigned char *out, size_t capacity, int hidden, int include_ignored) {
    if (!root || !relative || !stamp || !out || !*relative || *relative == '/' ||
        strlen(relative) >= PATH_MAX - 1 || strpbrk(relative, "\r\n")) return -1;
    struct plugin_scan *s = red_project_scan_with_filters(root, hidden, state_path, state_id,
                                                         config_path, config_id, include_ignored);
    if (!s) return -1;
    int result = -1;
    char copy[PATH_MAX];
    strcpy(copy, relative);
    char *rest = copy, *part;
    while ((part = strsep(&rest, "/")) != NULL) {
        if (!*part || excluded_name(s->rules, part)) goto done;
        struct scan_level level = s->levels[s->depth - 1];
        int parent = dirfd(level.dir);
        strcpy(s->path + level.length, part);
        if (ignored(s->rules, s->path, part, rest != NULL)) goto done;
        if (rest) {
            if (s->depth >= MAX_DEPTH) goto done;
            int child = openat(parent, part, scan_flags);
            if (child < 0) goto done;
            size_t n = strlen(s->path);
            s->path[n] = '/';
            if (push_level(s, child, n + 1)) goto done;
            continue;
        }
        if (fstatat(parent, part, &s->last, AT_SYMLINK_NOFOLLOW) ||
            !S_ISREG(s->last.st_mode) || s->last.st_nlink != 1 || !(s->last.st_mode & 0444) ||
            protected_file(state_path, state_id, &s->last) ||
            protected_file(config_path, config_id, &s->last)) goto done;
        s->readable = 1;
        int n = red_scan_read(s, out, capacity);
        unsigned char found[32];
        if (n <= 0 || !red_scan_stamp(s, out, (size_t)n, found) ||
            memcmp(found, stamp, sizeof found)) goto done;
        result = n;
    }
done:
    red_scan_close(s);
    return result;
}

int red_project_read_filtered(const char *root, const char *relative, const unsigned char *stamp,
                              const char *state_path, const uint64_t *state_id,
                              const char *config_path, const uint64_t *config_id,
                              unsigned char *out, size_t capacity, int hidden) {
    return red_project_read_with_filters(root, relative, stamp, state_path, state_id,
                                         config_path, config_id, out, capacity, hidden, 0);
}

int red_project_read(const char *root, const char *relative, const unsigned char *stamp,
                     const char *state_path, const uint64_t *state_id,
                     const char *config_path, const uint64_t *config_id,
                     unsigned char *out, size_t capacity) {
    return red_project_read_filtered(root, relative, stamp, state_path, state_id,
                                     config_path, config_id, out, capacity, 0);
}
