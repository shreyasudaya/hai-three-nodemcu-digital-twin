base="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.tools"
export ARDUINO_DIRECTORIES_DATA="$base/data" ARDUINO_DIRECTORIES_USER="$base/user" ARDUINO_DIRECTORIES_DOWNLOADS="$base/downloads"
export ARDUINO_CONFIG_FILE="$base/arduino-cli.yaml"
mkdir -p "$base"
