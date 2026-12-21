// Physical, bounded directory traversal for the K1 literal matcher.
#include <errno.h>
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

static int ignored(struct walk *walk, const char *path, const FTSENT *entry) {
    if (*entry->fts_name == '.') return 1;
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
            if (entry->fts_info != FTS_D) continue;
            memcpy(pattern, rule, n-1);
            pattern[n-1] = '\0';
            rule = pattern;
        }
        const char *target = rooted || strchr(rule, '/') ? path : entry->fts_name;
        if (!fnmatch(rule, target, FNM_PATHNAME)) ignore = !negate;
    }
    return ignore;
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
        if (ignored(walk, path, entry) || entry->fts_level >= MAX_DEPTH) {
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
