import os
import shutil
import requests
import logging

logger = logging.getLogger(__name__)

TMPFILES_API_URL = "https://tmpfiles.org/api/v1/upload"
PREVIEW_PORT = os.getenv("PREVIEW_PORT", "8080")

def create_and_upload_zip(source_dir: str, zip_filename: str = "showroom") -> str | None:
    """
    Zips the given directory, uploads it to transfer.sh, and returns the download URL.
    Returns None if upload fails.
    """
    if not os.path.exists(source_dir):
        logger.error(f"Source directory {source_dir} not found.")
        return None

    # 1. Create the local ZIP
    zip_path = None
    try:
        zip_path_raw = shutil.make_archive(zip_filename, 'zip', source_dir)
        zip_path = zip_path_raw
    except Exception as e:
        logger.error(f"❌ Failed to archive directory: {e}")
        return None
    
    # 2. Upload with Multi-Tier Fallback Mechanism
    download_url = None
    # Disable system proxies to avoid handshake corruption
    CLEAN_PROXIES = {'http': None, 'https': None}
    
    # -- Attempt 1: TmpFiles.org (Standard SSL) --
    try:
        logger.info("Attempting upload to TmpFiles.org (Strict SSL)...")
        filename = os.path.basename(zip_path)
        with open(zip_path, 'rb') as f:
            files = {'file': (filename, f)}
            response = requests.post(TMPFILES_API_URL, files=files, timeout=20, proxies=CLEAN_PROXIES)
        
        if response.status_code == 200 and "<!doctype html>" not in response.text.lower():
            try:
                json_res = response.json()
                if json_res.get("status") == "success":
                    raw_url = json_res["data"]["url"]
                    download_url = raw_url.replace("tmpfiles.org/", "tmpfiles.org/dl/")
                    logger.info(f"✅ Successful (TmpFiles): {download_url}")
            except:
                import re
                match = re.search(r'(https?://tmpfiles\.org/\d+/[^"\s]+)', response.text)
                if match:
                    download_url = match.group(1).replace("tmpfiles.org/", "tmpfiles.org/dl/")
                    logger.info(f"✅ Successful (TmpFiles Regex): {download_url}")
        elif "<!doctype html>" in response.text.lower():
             logger.warning("⚠️ TmpFiles blocked by network security page.")
    except Exception as e:
        logger.warning(f"⚠️ TmpFiles failed (Standard SSL): {e}")

    # -- Attempt 2: Pixeldrain (High Reliability + Insecure Fallback) --
    if not download_url:
        try:
            logger.info("Falling back to Pixeldrain (Unverified SSL)...")
            with open(zip_path, 'rb') as f:
                # verify=False is often the only way through intercepting firewalls
                response = requests.post("https://pixeldrain.com/api/file/", files={'file': f}, timeout=20, 
                                        proxies=CLEAN_PROXIES, verify=False)
            
            if response.status_code == 201 or response.status_code == 200:
                json_res = response.json()
                f_id = json_res.get("id")
                download_url = f"https://pixeldrain.com/api/file/{f_id}"
                logger.info(f"✅ Successful (Pixeldrain): {download_url}")
        except Exception as e:
             logger.warning(f"⚠️ Pixeldrain failed: {e}")

    # -- Attempt 3: File.io (Unverified SSL) --
    if not download_url:
        try:
            logger.info("Falling back to File.io (Unverified SSL)...")
            with open(zip_path, 'rb') as f:
                response = requests.post("https://file.io", files={'file': f}, timeout=20, 
                                        proxies=CLEAN_PROXIES, verify=False)
            
            if response.status_code == 200:
                json_res = response.json()
                if json_res.get("success"):
                    download_url = json_res.get("link")
                    logger.info(f"✅ Successful (File.io): {download_url}")
        except Exception as e:
            logger.warning(f"⚠️ File.io failed: {e}")

    # -- Attempt 4: BashUpload (Plain HTTP as Absolute Last Resort) --
    if not download_url:
        try:
            logger.info("Final fallback: BashUpload (Plain HTTP)...")
            filename = os.path.basename(zip_path)
            with open(zip_path, 'rb') as f:
                # Bashupload accepts stream to http://bashupload.com/filename
                response = requests.put(f"http://bashupload.com/{filename}", data=f, timeout=30, proxies=CLEAN_PROXIES)
            
            if (response.status_code == 200) and ("<!doctype html>" not in response.text.lower()):
                download_url = response.text.strip()
                logger.info(f"✅ Successful (BashUpload): {download_url}")
            else:
                logger.warning("⚠️ BashUpload blocked by network security page.")
        except Exception as e:
            logger.warning(f"⚠️ BashUpload failed: {e}")

    # -- Final Fallback: Local Hosting (Bypasses all network blocks) --
    if not download_url:
        try:
            logger.info("Ultimate Fallback: Providing Local Download Link...")
            local_zip_name = f"{zip_filename}.zip"
            local_dest = os.path.join(source_dir, local_zip_name)
            
            # Copy the zip to the showroom root so Vite can serve it
            shutil.copy2(zip_path, local_dest)
            
            # Construct local URL
            download_url = f"http://localhost:{PREVIEW_PORT}/{local_zip_name}"
            logger.info(f"✅ Successful (Local Host): {download_url}")
            logger.info(f"💾 File also available at: {local_dest}")
        except Exception as e:
            logger.error(f"❌ Local hosting fallback failed: {e}")

    if not download_url:
        logger.error(f"❌ All export providers failed. Check network/VPN/Proxy settings.")

    # -- Cleanup --
    if zip_path and os.path.exists(zip_path):
        try:
            os.remove(zip_path)
        except: pass

    return download_url
            
    return None
