[ninja_ml_gateway]
param.connection = <string>
    * Name of the gateway connection to use (from Configuration page)
    * Maps to a record in the ninja_gateway_connections KV Store collection
    * Default: default

param.module = <string>
    * Target module: auto, drift, data_quality, ml_lifecycle, es, feedback
    * "auto" lets the gateway decide based on search content
    * Default: auto

param.severity_threshold = <string>
    * Minimum severity to report (info, low, medium, high, critical)
    * Default: medium
