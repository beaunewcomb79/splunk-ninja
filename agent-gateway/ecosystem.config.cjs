// pm2 definition for the Splunk Ninja gateway. Register once with:
//   pm2 start ecosystem.config.cjs && pm2 save
// The gateway reads agent-gateway/.env at every start, so after changing .env or
// the code, run:  pm2 restart splunk-ninja-gateway
// Always one instance: it runs one build at a time and owns the runs/ folder.
const path = require('path')
const logs = path.join(process.env.HOME, 'Library/Logs/pm2')

module.exports = {
  apps: [
    {
      name: 'splunk-ninja-gateway',
      script: path.join(__dirname, 'run-gateway.sh'),
      interpreter: 'none',
      cwd: __dirname,
      instances: 1,
      exec_mode: 'fork',
      watch: false,
      autorestart: true,
      restart_delay: 3000,
      merge_logs: true,
      max_memory_restart: '1G',
      out_file: path.join(logs, 'splunk-ninja-gateway-out.log'),
      error_file: path.join(logs, 'splunk-ninja-gateway-error.log'),
      log_date_format: 'YYYY-MM-DD HH:mm:ss Z',
      // Long enough to stop Claude and record an interrupted build.
      kill_timeout: 15000,
    },
  ],
}
