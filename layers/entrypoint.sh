#!/bin/bash
# Exit immediately if a command exits with a non-zero status,
# or if an uninitialized variable is used.
set -euo pipefail
sleep 2000

# Fallback to environment variable if positional argument isn't provided
S3_BUCKET="${1:-${AWS_S3_BUCKET:-}}"
LOCAL_LAYERS_DIR="/layers"
LOCAL_LAMBDAS_DIR="/lambdas"

# 1. Validation Checks
if [ -z "$S3_BUCKET" ]; then
    echo "ERROR: Missing required target S3 bucket." >&2
    echo "Usage: $0 <s3_bucket_name>" >&2
    echo "Or set the AWS_S3_BUCKET environment variable." >&2
    exit 1
fi

if [ ! -d "$LOCAL_LAYERS_DIR" ] && [ ! -d "$LOCAL_LAMBDAS_DIR" ]; then
    echo "ERROR: Neither '$LOCAL_LAYERS_DIR' nor '$LOCAL_LAMBDAS_DIR' exists." >&2
    exit 1
fi

# Check if there are actually any zip files to process
# This prevents the loop from executing on a literal '*.zip' string if empty
shopt -s nullglob
zip_files=()
for dir in "$LOCAL_LAYERS_DIR" "$LOCAL_LAMBDAS_DIR"; do
    if [ -d "$dir" ]; then
        for file in "$dir"/*.zip; do
            zip_files+=("$file")
        done
    fi
 done

if [ ${#zip_files[@]} -eq 0 ]; then
    echo "Warning: No .zip files found in $LOCAL_LAYERS_DIR or $LOCAL_LAMBDAS_DIR to upload."
    exit 0
fi

echo "--> Found ${#zip_files[@]} zip file(s) to upload."

# 2. Iterate and upload each zip file
for file_path in "${zip_files[@]}"; do
    file_name=$(basename "$file_path")
    case "$file_path" in
        "$LOCAL_LAYERS_DIR"/*)
            s3_prefix="layers"
            ;;
        "$LOCAL_LAMBDAS_DIR"/*)
            s3_prefix="lambdas"
            ;;
        *)
            echo "ERROR: Unable to determine S3 prefix for $file_path" >&2
            exit 1
            ;;
    esac

    s3_destination="s3://$S3_BUCKET/$s3_prefix/$file_name"
    
    echo "--> Uploading $file_name to $s3_destination..."
    
    if aws s3 cp "$file_path" "$s3_destination" --no-progress; then
        echo "    Success: $file_name uploaded cleanly."
    else
        echo "ERROR: Failed to upload $file_name to S3." >&2
        exit 1
    fi
done

echo "--> All zip files successfully synchronized to S3!"
