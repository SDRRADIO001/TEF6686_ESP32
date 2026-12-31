from pathlib import Path
import subprocess
root=Path(__file__).resolve().parents[1];out=root/'.pio/eibi-fix';out.mkdir(parents=True,exist_ok=True);s=(root/'src/eibi.cpp').read_text(encoding='utf8')
# Optional local schedule: use an official full file for real conversion verification.
import sys
sample=Path(sys.argv[1]) if len(sys.argv)>1 else out/'full.txt'
if not sample.exists():raise SystemExit('Pass a local eibi.txt file (>246547 bytes) as the first argument')
def part(a,b):i=s.index(a);return s[i:s.index(b,i)]
code=r"""
#include <cstdio>
#include <cstdlib>
#include <cassert>
#include <cstring>
#include <cctype>
#include <cstdint>
#include <vector>
#include <map>
#include <string>
#include <fstream>
using namespace std;using u8=uint8_t;
#define byte u8
struct String: string{using string::string;String(const string&s):string(s){}String(int v):string(to_string(v)){}String(long v):string(to_string(v)){}String(unsigned long v):string(to_string(v)){}String(unsigned v):string(to_string(v)){} };
uint32_t now;unsigned long millis(){return now;}void delay(unsigned n){now+=n;}
int mode,tries,failWrite,renames,failRename;string dataIn;
struct FontSprite{static void *ArenaFree(size_t n){alignas(4) static uint8_t a[56320];assert(n<=sizeof a);return a;}};
struct IPAddress{int v;IPAddress(int a=1,int=0,int=0,int=0):v(a){}bool operator==(IPAddress a)const{return a.v==v;}String toString(){return "host";}};
IPAddress resolveHost(const char*){return {};}
struct {int status(){return 1;}}WiFi;const int WL_CONNECTED=1;
struct {int getFreeHeap(){return 65536;}int getMaxAllocHeap(){return 32768;}}ESP;
struct WiFiClient{
 string response;size_t pos=0;bool active=false;
 bool connect(IPAddress,int,int){active=true;return true;}bool connect(const char*,int){return true;}
 void stop(){active=false;}bool connected(){return active&&(pos<response.size()||(mode==2&&tries==1));}
 int available(){return int(response.size()-pos);}int read(){return response[pos++];}int read(uint8_t *buf,int n){memcpy(buf,response.data()+pos,n);pos+=n;return n;}
 size_t print(const char*req){string request=req;pos=0;++tries;size_t from=0,total=dataIn.size();auto r=request.find("Range: bytes=");if(r!=string::npos)from=stoul(request.substr(r+13));
 if(tries>1&&mode!=0){assert(from==246547);assert(request.find("If-Range: \"same\"")!=string::npos);}
 response=from&&mode!=4?"HTTP/1.1 206 Partial Content\r\n":"HTTP/1.1 200 OK\r\n";
 response+="ETag: \""+string(mode==5&&from?"changed":"same")+"\"\r\nContent-Length: "+to_string(total-from)+"\r\n";
 if(from)response+="Content-Range: bytes "+to_string(from+(mode==3))+"-"+to_string(total-1)+"/"+to_string(total)+"\r\n";
 response+="\r\n"+dataIn.substr(from,mode&&!from?246547:mode==6?0:string::npos);return request.size();}
};
map<string,vector<uint8_t>> disk;
namespace fs{struct File{string key;size_t pos=0;operator bool()const{return !key.empty();}size_t size(){return disk[key].size();}size_t position(){return pos;}bool seek(size_t p){pos=p;return true;}size_t read(uint8_t*b,size_t n){if(pos+n>size())return 0;memcpy(b,disk[key].data()+pos,n);pos+=n;return n;}size_t write(uint8_t*b,size_t n){if(failWrite)return 0;disk[key].insert(disk[key].end(),b,b+n);pos+=n;return n;}void close(){key.clear();}};}
struct {fs::File open(string k,string m){if(m=="r"&&!disk.count(k))return {};if(m=="w")disk[k].clear();return {k};}bool exists(string k){return disk.count(k);}bool remove(string k){return disk.erase(k);}bool rename(string a,string b){if(++renames==failRename||!disk.count(a)||disk.count(b))return false;disk[b]=disk[a];disk.erase(a);return true;}}SPIFFS;
unsigned long EibiFreeBytes(){return 500000;}String eibiDetail;int eibiError;bool eibiChecked,eibiPresent,eibiDirty;
"""+part('#define EIBI_FILE','struct EibiEntry')+part('static bool readTrailer','static void refreshStatus')+r"""
void refreshStatus(){fs::File file=SPIFFS.open(EIBI_FILE,"r");EibiTrailer t;eibiPresent=file&&readTrailer(file,t);}
"""+part('struct StringTable','// hostByName')+s[s.index('static bool readHttpLine'):]+r"""
int main(int argc,char**argv){ifstream input(argv[1],ios::binary);dataIn.assign(istreambuf_iterator<char>(input),{});assert(dataIn.size()>246547);
 assert(EibiDownload(nullptr));auto correct=disk[EIBI_FILE];assert(correct.size()>90000); EibiTrailer tr{};memcpy(&tr,correct.data()+correct.size()-sizeof(tr),sizeof(tr));printf("records=%u bytes=%zu\n",unsigned(tr.records),correct.size());
 for(mode=1;mode<=6;mode++){
  tries=renames=0;now=0;bool ok=EibiDownload(nullptr);assert(ok==(mode<=2));assert(disk[EIBI_FILE]==correct&&tries<=4);if(ok)assert(tries==2);
 }
 mode=0;failWrite=1;assert(!EibiDownload(nullptr)&&eibiError==8&&disk[EIBI_FILE]==correct);failWrite=0;
 renames=0;failRename=2;assert(!EibiDownload(nullptr)&&disk[EIBI_FILE]==correct);
 puts("PASS schedule: truncated & idle resume identical, bad range/status/etag refused, retry bounded, write and rename faults keep old");}
"""
import os,shutil
if sample.resolve() != (out/'full.txt').resolve():shutil.copyfile(sample,out/'full.txt')
(out/'transfer.cpp').write_text(code,encoding='utf8')
subprocess.run(['g++','-pipe','-std=c++17','transfer.cpp','-o','transfer.exe'],cwd=out,env=os.environ.copy(),check=True)
subprocess.run([str(out/'transfer.exe'),'full.txt'],cwd=out,check=True,timeout=15)
