// Physical, bounded directory traversal for the K1 literal matcher.
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <fnmatch.h>
#include <fts.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

enum { MAX_RULES = 1024, MAX_PATTERN = 1024, MAX_DEPTH = 64 };

struct walk {
    FTS *tree;
    char root[PATH_MAX];
    char *rules[MAX_RULES];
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
    int result = 0;
    while (fgets(line, sizeof line, file)) {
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

static int ignored(struct walk *walk, const char *path, const char *name, int directory) {
    if (*name == '.') return 1;
    int ignore = 0;
    for (size_t i = 0; i < walk->count; i++) {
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
        // A leading globstar includes the root. In particular, **/*.md
        // matches doc.md even though fnmatch requires a literal slash.
        while (!strncmp(rule, "**/", 3)) {
            rule += 3;
            rooted = 0;
        }
        const char *target = rooted || strchr(rule, '/') ? path : name;
        if (!fnmatch(rule, target, FNM_PATHNAME)) ignore = !negate;
    }
    return ignore;
}

// Agent grants apply only to regular files immediately below the
// selected workspace. Recheck the current entry and ignore rules at
// each decision. Never resolve an alias supplied by a provider.
static int allowed_agent_file(const char *root, const char *name, int writing) {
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
    if (writing && !strcmp(lower, "red.toml")) return 0;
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
    int allowed = rules && !fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW) &&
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
    close(fd);
    return allowed;
}

int red_agent_file(const char *root, const char *name) {
    return allowed_agent_file(root, name, 0);
}

// Preflight only. The editor still uses the checked file writer and
// compares the approved preimage at save time.
int red_agent_writable(const char *root, const char *name) {
    return allowed_agent_file(root, name, 1);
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
struct scan_level { DIR *dir; size_t length; };
struct plugin_scan {
    struct walk *rules;
    struct scan_level levels[MAX_DEPTH];
    int recursive, depth, readable, listing_error;
    size_t base;
    struct stat last;
    char path[PATH_MAX];
};

void red_scan_close(struct plugin_scan *s) {
    if (!s) return;
    while (s->depth) closedir(s->levels[--s->depth].dir);
    red_walk_close(s->rules);
    free(s);
}

static int push_level(struct plugin_scan *s, int fd, size_t n) {
    DIR *dir = fdopendir(fd);
    if (!dir) { close(fd); return -1; }
    s->levels[s->depth++] = (struct scan_level){dir, n};
    return 0;
}

static const int scan_flags = O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC;

struct plugin_scan *red_scan_open(const char *root, const char *relative, int recursive) {
    if (!root || *root != '/' || !relative || !*relative ||
        strlen(relative) >= PATH_MAX - 1) return NULL;
    struct plugin_scan *s = calloc(1, sizeof *s);
    if (!s) return NULL;
    s->rules = calloc(1, sizeof *s->rules);
    s->recursive = recursive;
    int fd = open(root, scan_flags);
    if (fd < 0 || !s->rules || read_rules(s->rules, fd, ".gitignore") ||
        read_rules(s->rules, fd, ".ignore") || read_rules(s->rules, fd, ".rgignore")) goto fail;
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
                } else goto fail;
                close(fd);
                return s;
            }
            close(fd);
            fd = next;
            strcat(s->path, "/");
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

int red_scan_next(struct plugin_scan *s, unsigned char *out, size_t capacity) {
    if (!s || !out) return -1;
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
            s->depth--;
            continue;
        }
        const char *name = entry->d_name;
        if (*name == '.' || strpbrk(name, "\r\n")) continue;
        int parent = dirfd(level.dir);
        struct stat st;
        if (fstatat(parent, name, &st, AT_SYMLINK_NOFOLLOW)) continue;
        int directory = S_ISDIR(st.st_mode);
        if (!directory && (!S_ISREG(st.st_mode) || st.st_nlink != 1)) continue;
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

int red_scan_read(struct plugin_scan *s, unsigned char *out, size_t capacity) {
    if (!s || !s->readable || !out || capacity > 512 * 1024) return -1;
    s->readable = 0;
    struct scan_level level = s->levels[s->depth - 1];
    int fd = openat(dirfd(level.dir), s->path + level.length,
                    O_RDONLY | O_NONBLOCK | O_NOCTTY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return -1;
    struct stat st;
    int result = -1;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_nlink == 1 &&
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
        if (read(fd, &extra, 1) == 0) result = (int)used;
    }
done:
    close(fd);
    return result;
}
