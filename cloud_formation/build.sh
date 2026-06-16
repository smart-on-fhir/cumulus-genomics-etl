if [ -z "$CUMULUS_CODE_ARTIFACTS" ]; then
  echo "Error: CUMULUS_CODE_ARTIFACTS environment variable is not set."
  exit 1
fi

cd ../layers
rm *.zip
echo "Zipping source files for lambdas"
lambdas=("dispatch" "export" "hydrate_sample" "parse_headers" "parse_variants")
for lambda in "${lambdas[@]}"; do
  (cd "../${lambda}" && zip -x "__pycache__/*" -x ".pytest_cache/*" -r "../layers/${lambda}.zip" .)
done

echo Building and uploading layers...
docker build . -t cumulus-etl-layers
docker run --rm \
  -e AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" \
  -e AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" \
  -e AWS_SESSION_TOKEN="$AWS_SESSION_TOKEN" \
  -v .:/lambdas/  cumulus-etl-layers $CUMULUS_CODE_ARTIFACTS