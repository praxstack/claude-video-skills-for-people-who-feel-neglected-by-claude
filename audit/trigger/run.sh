#!/bin/bash
# run.sh id query : one headless session, record which skill (if any) it invokes
T=/tmp/claude-0/trig
cd $T/proj || exit 9
timeout 240 claude -p "$2" --max-turns 3 --output-format stream-json --verbose --disallowedTools "Bash Write Edit NotebookEdit WebFetch WebSearch Agent" > $T/out/$1.jsonl 2> $T/out/$1.err
echo "$1 exit $?"
