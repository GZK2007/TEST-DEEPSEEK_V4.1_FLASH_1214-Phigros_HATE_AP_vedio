import urllib.request, os, sys, time
jobs = [
 ("https://files.pythonhosted.org/packages/26/d1/a52c8d8e1cecf86725930170dfba1c7c1f59674ac8f131e96583aa41433d/opencv_python_headless-5.1.0.95-cp37-abi3-win_amd64.whl", r"E:\TEST_DS_FLASH1214\tools\wheels\opencv_python_headless-5.1.0.95-cp37-abi3-win_amd64.whl"),
 ("https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-12-14-12-45/ffmpeg-n8.1.4-24-ge1b5b997de-win64-gpl-shared-8.1.zip", r"E:\TEST_DS_FLASH1214\tools\ffmpeg.zip"),
]
for url, dst in jobs:
    if os.path.exists(dst) and os.path.getsize(dst) > 1000000:
        print("exists", dst, os.path.getsize(dst)); continue
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(dst+".part","wb") as f:
                total = int(r.headers.get("Content-Length") or 0); done=0; t0=time.time()
                while True:
                    b = r.read(1024*256)
                    if not b: break
                    f.write(b); done += len(b)
                    if total and (done % (10*1024*1024) < 1024*256):
                        print(os.path.basename(dst), f"{done/1e6:.1f}/{total/1e6:.1f} MB {done/1e6/(time.time()-t0):.1f} MB/s", flush=True)
            os.replace(dst+".part", dst)
            print("OK", dst, os.path.getsize(dst)); break
        except Exception as e:
            print("attempt", attempt, "failed", repr(e), flush=True); time.sleep(2)
