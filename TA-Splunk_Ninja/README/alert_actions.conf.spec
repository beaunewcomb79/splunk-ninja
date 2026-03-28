[ninja_ml_gateway]
param.gateway_url = <string>
    * URL of the Ninja ML Agent Gateway
    * Default: https://agent-gateway:8443

param.module = <string>
    * Target module for analysis (drift, data_quality, ml_lifecycle, es, feedback)
    * Default: drift

param.severity_threshold = <string>
    * Minimum severity to report (info, low, medium, high, critical)
    * Default: medium

param.gateway_token = <string>
    * Bearer token for gateway authentication
    * Optional: can also be set via GATEWAY_TOKEN environment variable
