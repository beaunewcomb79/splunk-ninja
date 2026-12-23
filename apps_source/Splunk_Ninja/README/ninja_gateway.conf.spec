[<name>]
gateway_url = <string>
    * URL of the Ninja ML Agent Gateway
    * Required

verify_ssl = <bool>
    * Whether to verify the gateway's TLS certificate
    * Default: false

timeout = <int>
    * Connection timeout in seconds
    * Default: 30

hec_url = <string>
    * URL of the Splunk HTTP Event Collector for the return path
    * The gateway uses this to write findings back to Splunk
    * Must be a base URL (scheme, host and port only) that the gateway host can reach.
      "localhost" means the gateway's own host or container.
    * The gateway may refuse hosts it does not allow; see GATEWAY_HEC_ALLOWED_HOSTS
    * If this or the token is missing, the gateway writes to its own configured HEC
    * Example: https://localhost:8088
    * Required for findings return path

hec_token = <string>
    * HEC token for writing findings back to Splunk
    * Required for findings return path

hec_index = <string>
    * Target index for findings written via HEC
    * Default: ml_analytics

hec_verify_ssl = <bool>
    * Whether to verify the HEC endpoint's TLS certificate
    * Default: false
