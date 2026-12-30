#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1 npm_config_offline=true npm_config_update_notifier=false
if [ -x .venv/bin/python ]; then PY="$PWD/.venv/bin/python"; else PY=python3; fi
"$PY" - <<'PY'
from importlib.metadata import version
from pathlib import Path
import sys
if sys.version_info < (3,12):
    sys.exit("需要已有的 Python 3.12 环境。未执行安装。")
for line in Path("requirements.lock").read_text().splitlines():
    if "==" not in line:
        continue
    name,locked=line.split("==")
    try:
        current=version(name)
    except ImportError:
        current=None
    if current!=locked:
        sys.exit(f"请使用已有的 requirements.lock 环境。缺少匹配版本 {name} {locked}。未执行安装。")
PY
if ! command -v node >/dev/null || ! command -v npm >/dev/null || [ ! -x web/node_modules/.bin/vite ] || [ ! -x web/node_modules/.bin/tsc ]; then
  echo '请使用已有 Node 和 web/package-lock.json 对应的 web/node_modules。未执行安装。'
  exit 1
fi
node -e 'for(const [name,v] of Object.entries({...require("./web/package.json").dependencies,...require("./web/package.json").devDependencies}))if(require("./web/node_modules/"+name+"/package.json").version!==v)throw Error("依赖版本不符 "+name)'
npm --prefix web run build
if [ "${1:-}" = "--check" ]; then exit 0; fi
DATA="$HOME/Library/Application Support/Psychohistory/CG12"
echo '服务启动成功后，在浏览器打开 http://127.0.0.1:8765/?workflow=local'
echo '在另一个终端读取本机令牌，粘贴到本机连接框。请勿分享。'
echo 'cat "$HOME/Library/Application Support/Psychohistory/CG12/token"'
echo '按 Control+C 停止。'
exec "$PY" -m psychohistory.cli --data "$DATA" serve --port 8765
