// Run only in a disposable fixture assembled by port.py.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

struct package_dir;
struct package_dir *red_package_open(const char *);
void red_package_close(struct package_dir *);
int red_package_read(struct package_dir *, const char *, unsigned char *, size_t);
int red_package_discover(const char *, char *, size_t);
int red_load_private(const char *, unsigned char *, size_t);
int red_store_private(const char *, const unsigned char *, size_t,
                      const unsigned char *, size_t, int);

int main(void) {
    char list[8192] = {0};
    assert(red_package_discover("plugins",list,sizeof list)==7);
    assert(!strcmp(list,"aaa\nzzz"));
    assert(red_package_discover("plugins",list,5)<0);
    assert(red_package_discover("overflow",list,sizeof list)<0);
    assert(red_package_discover("alias",list,sizeof list)<0);
    assert(!red_package_open("alias/"));
    struct package_dir *p=red_package_open("plugins/aaa");
    assert(p);
    assert(rename("plugins/aaa","moved")==0);
    assert(symlink("../elsewhere","plugins/aaa")==0);
    unsigned char data[128];
    assert(red_package_read(p,"src/main.lua",data,sizeof data)==6);
    assert(!memcmp(data,"pinned",6));
    assert(red_package_read(p,"src/main.lua",data,5)<0);
    const char *bad[]={"", ".", "..", "../elsewhere/src/main.lua", "/tmp/never",
                       "src/../src/main.lua","jump/main.lua","src/alias.lua","src","fifo","src//main.lua"};
    for(size_t i=0;i<sizeof bad/sizeof *bad;i++) assert(red_package_read(p,bad[i],data,sizeof data)<0);
    red_package_close(p);
    for (int i=0;i<1024;i++) {
        p=red_package_open("moved");
        assert(p);
        assert(red_package_read(p,"src/alias.lua",data,sizeof data)<0);
        red_package_close(p);
    }
    puts("Discovery order, directory pinning, limits, links, FIFO and cleanup passed");
    const unsigned char *first=(const unsigned char *)"old";
    const unsigned char *second=(const unsigned char *)"new";
    const char *file="data.json";
    struct stat st;
    assert(red_store_private(file,first,3,NULL,0,0)==0);
    assert(!stat(file,&st) && (st.st_mode&0777)==0600);
    assert(red_store_private(file,second,3,NULL,0,2)<0);
    assert(red_store_private(file,second,3,second,3,1)<0);
    assert(red_load_private(file,data,sizeof data)==3 && !memcmp(data,first,3));
    assert(red_store_private(file,second,3,first,3,1)==0);
    assert(!chmod(file,0644));
    assert(red_load_private(file,data,sizeof data)<0);
    assert(red_store_private(file,second,3,second,3,1)<0);
    assert(!chmod(file,0600));
    assert(!symlink(file,"state-link"));
    assert(red_load_private("state-link",data,sizeof data)<0);
    assert(!link(file,"duplicate"));
    assert(red_load_private(file,data,sizeof data)<0);
    assert(red_store_private(file,first,3,second,3,1)<0);
    puts("State creation, conflict handling, owner permissions and link rejection passed");
}
