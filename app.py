from flask import Flask, request, jsonify
import requests
import json
import threading
import time
from byte import Encrypt_ID, encrypt_api  # Daha önce yazdığın fonksiyonlar

app = Flask(__name__)

TOKEN_FILE = "token_eu.json"
CACHE_EXPIRY = 7 * 3600  # 7 saat
token_cache = {"tokens": [], "timestamp": 0}  # cache: {"tokens": [...], "timestamp": epoch_time}

# -------- Hesapları yükle --------
def load_accounts():
    try:
        with open("acc.txt", "r") as f:
            return json.load(f)  # {"uid": "pw", ...}
    except:
        return {}

# -------- Token dosyasını yükle --------
def load_token_file():
    try:
        with open(TOKEN_FILE, "r") as f:
            return json.load(f)  # [{"token": "..."}, ...]
    except:
        return []

# -------- Token dosyasına kaydet --------
def save_token_file(token_list):
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_list, f, indent=4)

# -------- UID + PW'den JWT al --------
def get_jwt_token(uid, password):
    url = f"https://s1x-aymen-jwt.vercel.app/get?uid={uid}&password={password}"
    try:
        r = requests.get(url)
        if r.status_code == 200:
            return r.json().get("token")
    except:
        pass
    return None

# -------- Tüm tokenleri cache veya dosyadan al --------
def get_tokens():
    now = time.time()
    # 1) Cache geçerli ise kullan
    if token_cache["tokens"] and now - token_cache["timestamp"] < CACHE_EXPIRY:
        return token_cache["tokens"]

    # 2) Dosyadan token oku
    tokens = load_token_file()
    if tokens and now - token_cache["timestamp"] < CACHE_EXPIRY:
        token_cache["tokens"] = tokens
        token_cache["timestamp"] = now
        return tokens

    # 3) Yeni token al (UID + PW ile)
    accounts = load_accounts()
    new_tokens = []
    for uid, pw in accounts.items():
        token = get_jwt_token(uid, pw)
        if token:
            new_tokens.append({"token": token})

    # Dosyaya kaydet
    save_token_file(new_tokens)

    # Cache güncelle
    token_cache["tokens"] = new_tokens
    token_cache["timestamp"] = now

    return new_tokens

# -------- Arkadaş isteği gönderme --------
def send_friend_request(token, target_uid, results):
    encrypted_id = Encrypt_ID(target_uid)
    payload = f"08a7c4839f1e10{encrypted_id}1801"
    encrypted_payload = encrypt_api(payload)

    url = "https://clientbp.ggblueshark.com/RequestAddingFriend"
    headers = {
        "Expect": "100-continue",
        "Authorization": f"Bearer {token}",
        "X-Unity-Version": "2018.4.11f1",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB51",
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(bytes.fromhex(encrypted_payload))),
        "User-Agent": "Free%20Fire/2019117061 CFNetwork/1399 Darwin/22.1.0",
        "Host": "clientbp.common.ggbluefox.com",
        "Connection": "keep-alive",
        "Accept-Encoding": "gzip, deflate, br"
    }

    try:
        resp = requests.post(url, headers=headers, data=bytes.fromhex(encrypted_payload))
        if resp.status_code == 200:
            results["success"] += 1
        else:
            results["failed"] += 1
    except:
        results["failed"] += 1

# -------- API endpoint --------
@app.route("/send_requests", methods=["GET"])
def send_requests():
    target_uid = request.args.get("uid")
    if not target_uid:
        return jsonify({"error": "uid parameter is required"}), 400

    tokens = get_tokens()
    if not tokens:
        return jsonify({"error": "No tokens available"}), 500

    results = {"success": 0, "failed": 0}
    threads = []

    for entry in tokens:
        token = entry["token"]
        t = threading.Thread(target=send_friend_request, args=(token, target_uid, results))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    status = 1 if results["success"] > 0 else 2

    return jsonify({
        "success_count": results["success"],
        "failed_count": results["failed"],
        "status": status
    })

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)