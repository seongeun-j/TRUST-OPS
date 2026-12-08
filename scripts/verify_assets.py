import hashlib
import json
from pathlib import Path

# 1. 공식 파일 경로 설정
ROOT = Path(__file__).resolve().parents[1]

ASSET_DIR = (
    ROOT
    / "official"
    / "t04-real-information-board-public-v1"
)

MANIFEST_PATH = ASSET_DIR / "asset-manifest.json"

# 2. 공식 manifest 불러오기
with MANIFEST_PATH.open("r", encoding="utf-8") as f:
    manifest = json.load(f)

passed = 0
failed = 0

print("=" * 60)
print("TRUST OPS - Asset Integrity Verification")
print("=" * 60)

# 3. 파일별 무결성 검증
for item in manifest["files"]:

    relative_path = item["path"]
    file_path = ASSET_DIR / relative_path

    # 파일 존재 여부 확인
    if not file_path.is_file():
        print(f"[FAIL] {relative_path} - File missing")
        failed += 1
        continue

    # 원본 파일을 바이트 단위로 읽기
    file_data = file_path.read_bytes()

    # 실제 파일 크기와 SHA-256 계산
    actual_size = len(file_data)
    actual_hash = hashlib.sha256(file_data).hexdigest()

    # 공식 manifest 값과 비교
    size_match = actual_size == item["bytes"]
    hash_match = actual_hash == item["sha256"]

    if size_match and hash_match:
        print(f"[PASS] {relative_path}")
        passed += 1

    else:
        print(f"[FAIL] {relative_path}")
        print(f"  Size match : {size_match}")
        print(f"  Hash match : {hash_match}")
        failed += 1

# 4. 최종 검증 결과
print("=" * 60)
print(f"Total : {passed + failed}")
print(f"PASS  : {passed}")
print(f"FAIL  : {failed}")

if failed == 0 and passed == 17:
    print("RESULT: INTEGRITY VERIFIED")
else:
    print("RESULT: INTEGRITY CHECK FAILED")
    raise SystemExit(1)

print("=" * 60)