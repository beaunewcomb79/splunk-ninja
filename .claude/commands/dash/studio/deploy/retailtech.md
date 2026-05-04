Push a Dashboard Studio XML file to retailtech Splunk via REST API: $ARGUMENTS

## Parse Arguments

- **App** (required): Destination Splunk app on the search head (e.g., `zenith`, `apple`). This is the app the dashboard will be installed into on retailtech, NOT the local project folder name.
- **XML file** (required): Path to the `.xml` file to deploy

If either argument is missing, stop and ask for it.

## Steps

1. Extract the dashboard view name from the XML filename (strip path and `.xml` extension).

2. Check if the view already exists:

```bash
curl -sk -H "Authorization: Bearer $SPLUNK_TOKEN_RETAILTECH" \
  "https://retailtech.splunk.apple.com:8089/servicesNS/nobody/<APP>/data/ui/views/<VIEW_NAME>?output_mode=json" \
  -o /dev/null -w "%{http_code}"
```

3. Deploy — **create** (POST to collection) or **update** (POST to existing view):

If view does NOT exist (404):
```bash
curl -sk -H "Authorization: Bearer $SPLUNK_TOKEN_RETAILTECH" \
  "https://retailtech.splunk.apple.com:8089/servicesNS/nobody/<APP>/data/ui/views" \
  -d "name=<VIEW_NAME>" --data-urlencode "eai:data@<XML_FILE>" \
  -o /tmp/deploy-result.txt -w "%{http_code}"
```

If view exists (200):
```bash
curl -sk -H "Authorization: Bearer $SPLUNK_TOKEN_RETAILTECH" \
  "https://retailtech.splunk.apple.com:8089/servicesNS/nobody/<APP>/data/ui/views/<VIEW_NAME>" \
  --data-urlencode "eai:data@<XML_FILE>" \
  -o /tmp/deploy-result.txt -w "%{http_code}"
```

4. Verify HTTP 200/201. If not, show the error from `/tmp/deploy-result.txt`.

5. Reload views (no restart needed):

```bash
curl -sk -H "Authorization: Bearer $SPLUNK_TOKEN_RETAILTECH" \
  "https://retailtech.splunk.apple.com:8089/servicesNS/nobody/<APP>/data/ui/views/_reload" -X POST
```

6. Report the live URL: `https://retailtech.splunk.apple.com/en-US/app/<APP>/<VIEW_NAME>`
