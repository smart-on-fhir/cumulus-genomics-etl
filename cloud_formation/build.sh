echo Building and copying layers...
mkdir layers
cd ../layers/
docker build . -t cumulus-etl-layers
docker run --rm \
  -e AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" \
  -e AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" \
  -e AWS_SESSION_TOKEN="$AWS_SESSION_TOKEN" \
  -v ../cloud_formation/layers/:/output/  cumulus-etl-layers $CUMULUS_CODE_ARTIFACTS