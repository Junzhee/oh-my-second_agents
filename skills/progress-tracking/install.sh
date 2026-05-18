#!/usr/bin/env bash
# progress-kit installer — stdlib only, nothing to compile or download.
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

chmod +x "$DIR/bin/progress"

echo "progress-kit installed at: $DIR"
echo
echo "Next steps:"
echo "  1) start the dashboard:    $DIR/bin/progress serve"
echo "                             open http://127.0.0.1:8787"
echo "  2) wire Claude Code hook:  $DIR/bin/progress install-claude-hook"
echo "  3) (optional) add to PATH: export PATH=\"$DIR/bin:\$PATH\""
echo
echo "Requires only python3 (3.9+). No pip install, no venv."
