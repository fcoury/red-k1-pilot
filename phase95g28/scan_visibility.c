// The test owns its entire root. Verify both traversal and the checked destination.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "../src/platform/walk.c"

static uint64_t state[2], config[2];
static unsigned char stamp[32];
static char workspace[PATH_MAX];

static void put(const char *p, const char *text) {
    FILE *file = fopen(p, "w");
    assert(file);
    assert(fputs(text, file) >= 0);
    assert(fclose(file) == 0);
}

static void private_file(const char *path, const char *alias, uint64_t id[2]) {
    put(path, "private-original\n");
    struct stat st;
    assert(!stat(path, &st));
    id[0] = st.st_dev;
    id[1] = st.st_ino;
    assert(!rename(path, alias));
    put(path, "private-replaced\n");
}

static void check(int mode) {
    struct plugin_scan *s = mode < 0 ? red_scan_open(workspace, ".", 1) :
        red_project_scan(workspace, mode, ".state", state, ".config", config);
    assert(s);
    unsigned char name[4096], bytes[4096];
    int found = 0;
    for (;;) {
        int n = red_scan_next(s, name, sizeof name - 1);
        if (!n) break;
        if (n == -2 || (n > 0 && name[0] == 2)) continue;
        assert(n > 1 && n < (int)sizeof name);
        name[n] = 0;
        const char *p = (char *)name + 1;
        int count = red_scan_read(s, bytes, sizeof bytes);
        assert(count >= 0);
        if (!strcmp(p, "plain.txt")) found |= 1;
        else if (!strcmp(p, ".leaf")) found |= 2;
        else if (!strcmp(p, ".sub/.deep")) {
            assert(red_scan_stamp(s, bytes, count, stamp));
            found |= 4;
        } else if (!strcmp(p, ".sub/normal")) found |= 8;
        else if (!strcmp(p, ".github/note")) found |= 16;
        else if (strcmp(p, ".ignore") && strcmp(p, ".sub/.rgignore")) {
            fprintf(stderr, "unexpected path %s\n", p);
            abort();
        }
    }
    assert(found == (mode == 1 ? 31 : 1));
    red_scan_close(s);
}

static int recheck(const char *path, int hidden) {
    unsigned char out[4096];
    return red_project_read_filtered(workspace, path, stamp, ".state", state,
        ".config", config, out, sizeof out, hidden);
}

int main(void) {
    assert(getcwd(workspace, sizeof workspace));
    for (const char **p = (const char *[]){".sub",".git",".bare",".github",NULL}; *p; p++)
        assert(!mkdir(*p, 0700));
    put("plain.txt","visible\n"); put(".leaf","hidden\n");
    put(".sub/.deep","hidden\n");put(".sub/normal","hidden\n");
    put(".github/note","hidden\n"); put(".git/skip","metadata\n");
    put(".bare/skip","metadata\n"); put(".ignore",".omitted\n");
    put(".omitted","ignored\n"); put(".sub/.rgignore","local\n");
    put(".sub/local","ignored\n");
    assert(!symlink("plain.txt", ".alias"));
    assert(!symlink(".sub", ".dir-link"));
    assert(!mkfifo(".pipe",0600));
    put(".hard","hardlink\n");assert(!link(".hard",".hard2"));
    private_file(".state",".moved-state",state);
    private_file(".config",".moved-config",config);
    check(-1);
    check(0);
    check(1);
    assert(!red_project_scan(workspace, 2, "",state,"",config));
    assert(recheck(".sub/.deep",1)==7 && recheck(".sub/.deep",0)<0);
    assert(recheck("../.sub/.deep",1)<0 && recheck(".sub/../.sub/.deep",1)<0);
    assert(recheck(".dir-link/.deep",1)<0);
    put(".sub/.rgignore",".deep\n");assert(recheck(".sub/.deep",1)<0);
    put(".sub/.rgignore","local\n");assert(recheck(".sub/.deep",1)==7);
    assert(!mkdir(".sub/.git",0700) && !mkdir(".sub/.git/info",0700));
    put(".sub/.git/info/exclude","/.deep\n");assert(recheck(".sub/.deep",1)<0);
    put(".ignore","\xef\xbb\xbf.deep\n");
    put(".sub/.gitignore","!.deep\n");assert(recheck(".sub/.deep",1)<0);
    put(".sub/.ignore","!.deep\n");assert(recheck(".sub/.deep",1)==7);
    put(".sub/.rgignore","\xef\xbb\xbf.deep\n");assert(recheck(".sub/.deep",1)<0);
    put(".sub/.rgignore","local\n");assert(recheck(".sub/.deep",1)==7);
    put(".sub/.deep","changed\n");assert(recheck(".sub/.deep",1)<0);
    put(".sub/.deep","hidden\n");
    assert(!rename(".sub/.deep",".old"));
    put(".sub/.deep","hidden\n");assert(recheck(".sub/.deep",1)<0);
    // A project-specific BOM rule must never widen the legacy scan.
    put(".gitignore","plain.txt\n");
    put(".ignore","\xef\xbb\xbf!plain.txt\n");
    unsigned char out[4096];
    struct plugin_scan *legacy = red_scan_open(workspace, ".", 1);
    assert(legacy && !red_scan_next(legacy, out, sizeof out));
    red_scan_close(legacy);
    puts("visibility, aliases, private files and checked reopen passed");
}
