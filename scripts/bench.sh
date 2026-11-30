#!/usr/bin/env bash
# Run every model on every task: one solution.json per run.
# Usage: scripts/bench.sh [--list] [-h | --help]
set -u
cd "$(dirname "$0")/.." || exit 1 # paths below are from the repo root

# --------------------------------------------------------------- SETTINGS ----
# Edit them here, or override one for a single run: RUN=prompt_v2 make bench
TASKS=${TASKS:-mbpp_test}           # folder with the task_*.json files
RUN=${RUN:-$(date +%Y-%m-%d_%H-%M)} # results go to bench/<RUN>/
AGENT=${AGENT:-agent_mbpp}          # agent_swebench later

declare -A URLS=(
	[GROQ]=https://api.groq.com/openai/v1
	[GEMINI]=https://generativelanguage.googleapis.com/v1beta/openai
)

# One line per model: PROVIDER MODEL. Comment out a line to skip it.
MODELS=(
	"GROQ    openai/gpt-oss-120b"
	# "GROQ    openai/gpt-oss-20b" # native tool calls: HTTP 400
	"GROQ    qwen/qwen3.8-27b"
	# "GROQ    allam-2-7b"
	"GEMINI  gemini-3.5-flash"
	"GEMINI  gemini-3.5-flash-lite"
	# "GEMINI  gemini-3.8-flash"
	# "GEMINI  gemini-3.7-flash"
	# "GEMINI  gemini-3.6-flash"
	# "GEMINI  gemini-3.1-flash-lite"
	# "GEMINI  gemini-3.1-pro-preview"
	# "GEMINI  gemini-3-flash-preview"
	# "GEMINI  gemini-2.5-pro"
	# "GEMINI  gemini-2.5-flash"
	# "GEMINI  gemini-2.5-flash-lite"
)

# ------------------------------------------------------------------- HELP ----
usage() {
	cat <<EOF
Usage: scripts/bench.sh [--list] [-h | --help]

Run every model of MODELS on every task_*.json of TASKS, one after the other.
Results go to bench/<RUN>/<model>/<task>.json (+ <task>.log).
Settings (TASKS, RUN, AGENT, MODELS) are at the top of this file.

  --list       print the settings and the active models, then exit
  -h, --help   show this help and exit
EOF
}

list() {
	echo "TASKS=$TASKS  RUN=$RUN  AGENT=$AGENT"
	echo
	for entry in "${MODELS[@]}"; do
		read -r provider model <<<"$entry"
		printf "%-7s %s\n" "$provider" "$model"
	done
}

# ---------------------------------------------------------------- RUN ONE ----
# run_one PROVIDER MODEL TASK_FILE: run the agent once, print one line.
run_one() {
	local provider=$1 model=$2 task=$3
	local name out_dir start
	name=$(basename "$task" .json)
	out_dir="bench/$RUN/${model//\//_}" # openai/gpt-oss → openai_gpt-oss
	mkdir -p "$out_dir"

	printf "%-7s %-24s %-28s " "$provider" "$model" "$name"
	start=$SECONDS
	uv run python -m "$AGENT" --task-file "$task" \
		--output "$out_dir/$name.json" \
		--model-name "$model" --provider-url "${URLS[$provider]}" \
		>"$out_dir/$name.log" 2>&1

	# the CLI exits with 0 even when unsolved: read the result instead
	if grep -q '"success": true' "$out_dir/$name.json" 2>/dev/null; then
		solved=$((solved + 1))
		printf "✅ solved %4ds\n" $((SECONDS - start))
	# the provider failed, not the model (503, 429, timeout...)
	elif grep -q '"error": "API error' "$out_dir/$name.json" 2>/dev/null; then
		printf "⚠️ api error %4ds\n" $((SECONDS - start))
	else
		printf "❌ failed %4ds\n" $((SECONDS - start))
	fi
}

# ------------------------------------------------------------------- MAIN ----
case "${1:-}" in
-h | --help)
	usage
	exit 0
	;;
--list)
	list
	exit 0
	;;
"") ;;
*)
	echo "Unknown option: $1" >&2
	usage >&2
	exit 1
	;;
esac

tasks=("$TASKS"/task_*.json)
if [[ ! -e ${tasks[0]} ]]; then
	echo "No task_*.json in '$TASKS'" >&2
	exit 1
fi

echo "Creating bench/$RUN"
echo "Agent: $AGENT · Tasks: ${#tasks[@]} · Models: ${#MODELS[@]}"
echo

solved=0
total=0
# no `set -e`: one failed run must not stop the campaign
for entry in "${MODELS[@]}"; do
	read -r provider model <<<"$entry"
	for task in "${tasks[@]}"; do
		run_one "$provider" "$model" "$task"
		total=$((total + 1))
	done
done

echo
echo "Done: $solved/$total solved → bench/$RUN"
