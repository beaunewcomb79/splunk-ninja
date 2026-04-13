import { SettingsForm } from '@/components/settings/SettingsForm'
import { AgentList } from '@/components/settings/AgentList'

export function SettingsView() {
  return (
    <div className="max-w-2xl">
      <h1 className="text-lg font-semibold text-foreground">Settings</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        Configure the gateway endpoint and authentication token.
      </p>
      <div className="mt-6 flex flex-col gap-6">
        <SettingsForm />
        <AgentList />
      </div>
    </div>
  )
}
