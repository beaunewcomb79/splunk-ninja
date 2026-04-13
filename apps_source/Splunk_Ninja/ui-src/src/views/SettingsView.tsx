import { SettingsForm } from '@/components/settings/SettingsForm'

export function SettingsView() {
  return (
    <div className="max-w-2xl">
      <h1 className="text-lg font-semibold text-[#E8EEF2]">Settings</h1>
      <p className="mt-1 text-sm text-[#8A9BA8]">
        Configure the gateway endpoint and authentication token.
      </p>
      <div className="mt-6">
        <SettingsForm />
      </div>
    </div>
  )
}
