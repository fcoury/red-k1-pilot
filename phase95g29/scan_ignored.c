// All roots are created empty by port_ignored.py. Probe visibility at scan and open.
#include <assert.h>
#include "../src/platform/walk.c"

static char root[PATH_MAX];
static uint64_t state[2], config[2];
static unsigned char stamp[32], plain_stamp[2][2][32];

static void put(const char *name, const char *text) {
    FILE *f = fopen(name, "w");
    assert(f && fputs(text, f) >= 0 && !fclose(f));
}

static void protect(const char *name, const char *alias, uint64_t *id) {
    put(name, "old\n");
    struct stat st;
    assert(!stat(name, &st));
    id[0] = st.st_dev;
    id[1] = st.st_ino;
    assert(!rename(name, alias));
    put(name, "replacement\n");
}

static struct plugin_scan *start(int hidden, int include) {
    return red_project_scan_with_filters(root, hidden, "private", state, "config", config, include);
}

static void check(int hidden, int include) {
    struct plugin_scan *s = start(hidden, include);
    assert(s);
    unsigned char name[4096], bytes[4096];
    unsigned found = 0;
    for (;;) {
        int n = red_scan_next(s, name, sizeof name - 1);
        if (!n) break;
        if (n == -2 || (n > 0 && name[0] == 2)) continue;
        assert(n > 1 && n < (int)sizeof name);
        name[n] = 0;
        const char *p = (const char *)name + 1;
        int count = red_scan_read(s, bytes, sizeof bytes);
        assert(count >= 0);
        if (!strcmp(p, "plain")) {
            assert(red_scan_stamp(s, bytes, count, plain_stamp[hidden][include]));
            found |= 1;
        }
        else if (!strcmp(p, ".dot")) found |= 2;
        else if (!strcmp(p, "excluded")) found |= 4;
        else if (!strcmp(p, "cache/test")) found |= 8;
        else if (!strcmp(p, "nested/ignored")) found |= 16;
        else if (!strcmp(p, "cache/.dot")) {
            assert(red_scan_stamp(s, bytes, count, stamp));
            found |= 32;
        } else assert(!strcmp(p, ".ignore") || !strcmp(p, "nested/.rgignore"));
    }
    assert(found == (1u | (hidden ? 2u : 0) | (include ? 28u : 0) | (hidden && include ? 32u : 0)));
    red_scan_close(s);
}

static int open_target(const char *p, int hidden, int include) {
    unsigned char out[4096];
    return red_project_read_with_filters(root, p, stamp, "private", state, "config", config,
                                          out, sizeof out, hidden, include);
}

int main(void) {
    assert(getcwd(root, sizeof root));
    for (const char **d = (const char *[]){"cache","nested",".git",".bare",NULL}; *d; d++)
        assert(!mkdir(*d, 0700));
    for (const char **p = (const char *[]){"plain",".dot","excluded","cache/test","cache/.dot",
            "nested/ignored",".git/key",".bare/data",NULL}; *p; p++) put(*p,"match\n");
    put(".ignore","excluded\ncache/\n");
    put("nested/.rgignore","ignored\n");
    put("hard","match\n");
    assert(!link("hard","alias") && !symlink("cache","s") && !symlink("excluded",".link"));
    assert(!mkfifo("pipe",0600));
    protect("private","old-private",state);
    protect("config","old-config",config);
    assert(!start(0, 2) && !start(0, -1) && !start(2, 1));
    for (int hidden = 0; hidden <= 1; hidden++)
        for (int include = 0; include <= 1; include++) check(hidden,include);
    for (int h = 0; h <= 1; h++) {
        for (int i = 0; i <= 1; i++) {
            unsigned char out[64];
            for (int policy = 0; policy < 4; policy++) {
                int n = red_project_read_with_filters(root, "plain", plain_stamp[h][i],
                    "private", state, "config", config, out, sizeof out, policy / 2, policy % 2);
                assert(n == (policy == h * 2 + i ? 6 : -1));
            }
        }
    }
    assert(open_target("cache/.dot",1,1)==6);
    assert(open_target("cache/.dot",0,1)<0 && open_target("cache/.dot",1,0)<0);
    assert(open_target("cache/.dot",1,2)<0 && open_target("../cache/.dot",1,1)<0);
    assert(open_target("s/.dot",1,1)<0);
    assert(!rename("cache/.dot","old"));
    put("cache/.dot","match\n");
    assert(open_target("cache/.dot",1,1)<0);
    // Bad ignore input must still fail the ordinary scan. The explicit grant
    // can skip reading those rules altogether without following a FIFO.
    assert(!unlink(".ignore") && !mkfifo(".ignore",0600));
    assert(!start(1,0) && !red_scan_open(root, ".", 1));
    struct plugin_scan *s = start(1,1);
    assert(s);
    red_scan_close(s);
    puts("independent grants, exclusions, malformed rules and checked destination passed");
}
