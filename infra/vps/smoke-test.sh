#!/usr/bin/env bash
# Kiểm tra nhanh 5 bước sau triển khai (web, /health, packs, đăng nhập, credit).
set -euo pipefail

# Kiểm tra biến môi trường bắt buộc trước khi gọi mạng
missing=()
[[ -n "${SMOKE_EMAIL:-}" ]] || missing+=("SMOKE_EMAIL")
[[ -n "${SMOKE_PASSWORD:-}" ]] || missing+=("SMOKE_PASSWORD")
if [[ ${#missing[@]} -gt 0 ]]; then
	echo "Thiếu biến môi trường bắt buộc: ${missing[*]}" >&2
	exit 2
fi

WEB_URL="${SMOKE_WEB_URL:-http://localhost:3000}"
API_URL="${SMOKE_API_URL:-http://localhost:8000}"
MIN_PACKS="${SMOKE_MIN_PACKS:-7}"

# Bỏ dấu '/' thừa ở cuối URL
while [[ "$WEB_URL" == */ ]]; do WEB_URL="${WEB_URL%/}"; done
while [[ "$API_URL" == */ ]]; do API_URL="${API_URL%/}"; done

pass() {
	printf '[PASS] %s\n' "$1"
}

fail() {
	printf '[FAIL] %s: %s\n' "$1" "$2"
	exit 1
}

# Mô tả ngắn lỗi kết nối của curl
curl_error_reason() {
	case "$1" in
		6) echo "không phân giải được tên miền" ;;
		7) echo "không kết nối được tới server" ;;
		28) echo "hết thời gian chờ (10s)" ;;
		*) echo "lỗi kết nối (curl mã $1)" ;;
	esac
}

# Thoát chuỗi cho JSON (\, ", tab, xuống dòng)
json_escape() {
	local s="$1"
	s="${s//\\/\\\\}"
	s="${s//\"/\\\"}"
	s="${s//$'\t'/\\t}"
	s="${s//$'\r'/\\r}"
	s="${s//$'\n'/\\n}"
	printf '%s' "$s"
}

# Lấy giá trị chuỗi của một khóa JSON (hỗ trợ JSON nhiều dòng)
json_str_val() {
	local json="$1" key="$2"
	printf '%s' "$json" | tr -d '\r\n' | sed -nE "s/.*\"${key}\"[[:space:]]*:[[:space:]]*\"([^\"]*)\".*/\1/p"
}

# Gọi HTTP GET/POST và tách mã HTTP + nội dung phản hồi
http_code=""
http_body=""
do_request() {
	local step="$1" method="$2" url="$3" stdin_data="${4-}" config_data="${5-}"
	local resp rc=0
	if [[ -n "$config_data" ]]; then
		resp=$(printf '%s' "$config_data" | curl -s --max-time 10 -X "$method" -w '\n%{http_code}' --config - "$url") || rc=$?
	elif [[ -n "$stdin_data" ]]; then
		resp=$(printf '%s' "$stdin_data" | curl -s --max-time 10 -X "$method" -H "Content-Type: application/json" -w '\n%{http_code}' --data-binary @- "$url") || rc=$?
	else
		resp=$(curl -s --max-time 10 -X "$method" -w '\n%{http_code}' "$url") || rc=$?
	fi

	if [[ $rc -ne 0 ]]; then
		fail "$step" "$(curl_error_reason "$rc")"
	fi

	http_code="${resp##*$'\n'}"
	http_body="${resp%$'\n'*}"
}

# Bước 1: Giao diện web
do_request "Giao diện web" "GET" "${WEB_URL}/"
if [[ "$http_code" != "200" ]]; then
	fail "Giao diện web" "HTTP $http_code"
fi
pass "Giao diện web"

# Bước 2: API /health
do_request "API /health" "GET" "${API_URL}/health"
st="$(json_str_val "$http_body" "status")"
db="$(json_str_val "$http_body" "database")"
rd="$(json_str_val "$http_body" "redis")"
bad=()
[[ "$st" == "ok" ]] || bad+=("status=${st:-thiếu}")
[[ "$db" == "ok" ]] || bad+=("database=${db:-thiếu}")
[[ "$rd" == "ok" ]] || bad+=("redis=${rd:-thiếu}")
if [[ "$http_code" != "200" || ${#bad[@]} -gt 0 ]]; then
	detail="${bad[*]:-}"
	if [[ "$http_code" != "200" && -n "$detail" ]]; then
		fail "API /health" "HTTP $http_code ($detail)"
	elif [[ "$http_code" != "200" ]]; then
		fail "API /health" "HTTP $http_code"
	else
		fail "API /health" "$detail"
	fi
fi
pass "API /health"

# Bước 3: Danh sách gói môn
do_request "Danh sách gói môn" "GET" "${API_URL}/api/v1/packs"
if [[ "$http_code" != "200" ]]; then
	fail "Danh sách gói môn" "HTTP $http_code"
fi
pack_count="$(printf '%s' "$http_body" | { grep -oE '"pedagogical_framework"[[:space:]]*:' || true; } | wc -l | tr -d ' ')"
if [[ "$pack_count" -lt "$MIN_PACKS" ]]; then
	fail "Danh sách gói môn" "chỉ có $pack_count/$MIN_PACKS gói"
fi
pass "Danh sách gói môn ($pack_count gói)"

# Bước 4: Đăng nhập (không truyền mật khẩu qua tham số dòng lệnh, không in token/phản hồi)
email_esc="$(json_escape "$SMOKE_EMAIL")"
pass_esc="$(json_escape "$SMOKE_PASSWORD")"
login_payload="{\"email\":\"${email_esc}\",\"password\":\"${pass_esc}\"}"
do_request "Đăng nhập" "POST" "${API_URL}/api/v1/auth/login" "$login_payload"
if [[ "$http_code" != "200" ]]; then
	fail "Đăng nhập" "HTTP $http_code"
fi
access_token="$(json_str_val "$http_body" "access_token")"
if [[ -z "$access_token" ]]; then
	fail "Đăng nhập" "thiếu access_token"
fi
pass "Đăng nhập"

# Bước 5: Kiểm tra số dư credit (truyền token qua --config - để ẩn khỏi ps)
token_esc="$(json_escape "$access_token")"
auth_cfg="header = \"Authorization: Bearer ${token_esc}\""$'\n'
do_request "Số dư credit" "GET" "${API_URL}/api/v1/credits" "" "$auth_cfg"
if [[ "$http_code" != "200" ]]; then
	fail "Số dư credit" "HTTP $http_code"
fi
credit_balance="$(printf '%s' "$http_body" | tr -d '\r\n' | sed -nE 's/.*"credit_balance"[[:space:]]*:[[:space:]]*(-?[0-9]+)[[:space:]]*([,}]|$).*/\1/p')"
if [[ -z "$credit_balance" ]]; then
	fail "Số dư credit" "credit_balance không phải số nguyên"
fi
pass "Số dư credit ($credit_balance)"

echo "Hoàn tất: 5/5 bước đạt."
