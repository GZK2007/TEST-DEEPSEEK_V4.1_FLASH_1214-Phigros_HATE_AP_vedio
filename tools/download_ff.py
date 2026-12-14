import urllib.request, os, time
url="https://files.pythonhosted.org/packages/d9/07/73b19acba7237928a8199c5526d9370b842bf51db457c4cbe835d7d2b9cd/imageio_ffmpeg-0.8.2-py3-none-win_amd64.whl"
dst=r"E:\TEST_DS_FLASH1214\tools\wheels\imageio_ffmpeg-0.8.2-py3-none-win_amd64.whl"
for attempt in range(3):
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req,timeout=60) as r, open(dst+".part","wb") as f:
            while True:
                b=r.read(1024*256)
                if not b: break
                f.write(b)
        os.replace(dst+".part",dst); print("OK",os.path.getsize(dst)); break
    except Exception as e:
        print("fail",repr(e)); time.sleep(2)
