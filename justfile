blood := env_var_or_default("BLOOD", "blood")

default:
    @just --list

setup:
    {{ blood }} --frozen pkg fetch

check:
    {{ blood }} --frozen check
    {{ blood }} --frozen lint
    just test

test *args:
    time env BLOOD_NO_VERDICT_CACHE=1 {{ blood }} --frozen test --engine native {{ args }}

test-affected base:
    #!/usr/bin/env bash
    set -euo pipefail
    if git diff --quiet {{ quote(base) }} -- . ':(exclude)README.md' ':(exclude)LICENSE' ':(exclude).gitignore' ':(exclude)scripts'; then
        echo 'No Blood library test inputs changed.'
    else
        echo 'Running the Chromaprint library suite because its source or package inputs changed.'
        just test
    fi

test-upstream library:
    time python3 scripts/verify-upstream.py {{ quote(library) }}
