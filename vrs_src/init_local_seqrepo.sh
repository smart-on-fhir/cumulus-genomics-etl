#!/usr/bin/env bash
set -euo pipefail

REMOTE_INSTANCE="2024-12-20"
FULL_SEQREPO_ROOT="/tmp/seqrepo"
SLIM_SEQREPO_ROOT="./vrs_src/seqrepo"

# 1. Init and pull full seqrepo
# seqrepo --root-directory "$FULL_SEQREPO_ROOT" init
# seqrepo --root-directory "$FULL_SEQREPO_ROOT" pull --instance-name "$REMOTE_INSTANCE"

DB_PATH="${FULL_SEQREPO_ROOT}/${REMOTE_INSTANCE}/aliases.sqlite3"

if [[ ! -f "$DB_PATH" ]]; then
    echo "Error: SQLite database not found at $DB_PATH" >&2
    exit 1
fi

# 2. Fetch distinct namespaces into a bash array
mapfile -t NAMESPACES < <(sqlite3 "$DB_PATH" "SELECT DISTINCT namespace FROM seqalias ORDER BY namespace;")

if [[ ${#NAMESPACES[@]} -eq 0 ]]; then
    echo "Error: No namespaces found in $DB_PATH" >&2
    exit 1
fi

# 3. Prompt user for selection
echo -e "\nAvailable namespaces:"
for i in "${!NAMESPACES[@]}"; do
    echo "  $((i + 1))) ${NAMESPACES[$i]}"
done

echo -e "\nEnter the numbers of the namespaces you want (comma or space separated, e.g. 1,3,5):"
read -r -p "> " RAW_INPUT

# Clean up commas and split input into tokens
RAW_INPUT="${RAW_INPUT//,/ }"
read -r -a TOKENS <<< "$RAW_INPUT"

CHOSEN=()
for token in "${TOKENS[@]}"; do
    # Check if token is a valid integer
    if [[ "$token" =~ ^[0-9]+$ ]]; then
        idx=$((token - 1))
        if (( idx >= 0 && idx < ${#NAMESPACES[@]} )); then
            CHOSEN+=("${NAMESPACES[$idx]}")
        else
            echo "  Skipping out-of-range selection: $token"
        fi
    else
        echo "  Skipping invalid selection: $token"
    fi
done

if [[ ${#CHOSEN[@]} -eq 0 ]]; then
    echo "Error: No valid namespaces selected." >&2
    exit 1
fi

echo -e "\nSelected: $(IFS=, ; echo "${CHOSEN[*]}")"
read -r -p "Confirm? [y/N] " CONFIRM
if [[ "${CONFIRM,,}" != "y" ]]; then
    echo "Aborted."
    exit 1
fi

# 4. Initialize slim seqrepo directory
mkdir -p "$SLIM_SEQREPO_ROOT"
echo -e "\n$ seqrepo --root-directory $SLIM_SEQREPO_ROOT init"
seqrepo --root-directory "$SLIM_SEQREPO_ROOT" init

# 5. Export and load each chosen namespace
for namespace in "${CHOSEN[@]}"; do
    TMP_FASTA=$(mktemp --suffix=".fa" "${TMPDIR:-/tmp}/${namespace}_XXXXXX")

    echo -e "\nExporting namespace '${namespace}' to ${TMP_FASTA}..."
    echo "$ seqrepo --root-directory $FULL_SEQREPO_ROOT export --instance-name $REMOTE_INSTANCE --namespace $namespace"
    seqrepo --root-directory "$FULL_SEQREPO_ROOT" export \
        --instance-name "$REMOTE_INSTANCE" \
        --namespace "$namespace" > "$TMP_FASTA"

    echo "Reformatting FASTA file for import..."
    sed -i 's/:/_/g' $TMP_FASTA

    echo -e "\nLoading '${namespace}' into slim seqrepo..."
    echo "$ seqrepo --root-directory $SLIM_SEQREPO_ROOT load --namespace $namespace $TMP_FASTA"
    seqrepo --root-directory "$SLIM_SEQREPO_ROOT" load \
        --namespace "$namespace" \
        "$TMP_FASTA"

    rm -f "$TMP_FASTA"
    echo "Done with '${namespace}', temp file cleaned up."
done

echo -e "\nAll done! Slim seqrepo is ready at: ${SLIM_SEQREPO_ROOT}"