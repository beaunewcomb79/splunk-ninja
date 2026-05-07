import { useEffect, useRef, useState } from 'react'
import { X, Upload } from 'lucide-react'
import { motion } from 'framer-motion'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { importDashboardSource } from '@/lib/splunk'
import { useWorkflowStore } from '@/stores/workflowStore'

interface ImportSourceModalProps {
  format: 'json' | 'xml'
  projects: string[]
  onClose: () => void
}

export function ImportSourceModal({ format, projects, onClose }: ImportSourceModalProps) {
  const [source, setSource] = useState('')
  const [name, setName] = useState('')
  const [theme, setTheme] = useState('imported')
  const [project, setProject] = useState(projects[0] || 'default')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const dropRef = useRef<HTMLTextAreaElement | null>(null)
  const bumpBuildListVersion = useWorkflowStore((s) => s.bumpBuildListVersion)

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prev
    }
  }, [onClose])

  function onDrop(e: React.DragEvent) {
    e.preventDefault()
    const file = e.dataTransfer.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => {
      const text = String(reader.result || '')
      setSource(text)
      // If user hasn't typed a name, derive from filename
      if (!name) {
        const stem = file.name.replace(/\.(json|xml|txt)$/i, '').replace(/--.+$/, '')
        setName(stem)
      }
    }
    reader.readAsText(file)
  }

  async function handleImport() {
    setErr(null)
    if (!name.trim()) { setErr('Name is required'); return }
    if (!source.trim()) { setErr(`Paste or drop a ${format.toUpperCase()} source`); return }
    setBusy(true)
    try {
      await importDashboardSource({ source, name, project, theme })
      bumpBuildListVersion()
      onClose()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto" role="dialog" aria-modal="true" aria-label={`Import ${format.toUpperCase()}`}>
      <div className="absolute inset-0 bg-black/60" onClick={onClose} aria-hidden="true" />
      <motion.div
        initial={{ opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.22, ease: 'easeOut' }}
        className="relative z-10 w-full max-w-[640px] mx-[24px] my-[32px] glass-modal rounded-xl overflow-hidden"
      >
        <div className="flex items-center gap-[12px] p-[20px] pb-[12px] border-b border-white/8">
          <Upload size={20} className="text-accent" />
          <h2 className="text-[16px] font-semibold text-foreground">
            Import {format.toUpperCase()} source
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="ml-auto text-muted-foreground hover:text-foreground p-[4px] rounded transition-colors"
            aria-label="Close"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-[20px] flex flex-col gap-[14px]">
          <div className="grid grid-cols-2 gap-[12px]">
            <div className="flex flex-col gap-[4px]">
              <Label className="text-[11px] uppercase tracking-wider text-muted-foreground">Project</Label>
              <Select value={project} onValueChange={(v) => v != null && setProject(v)}>
                <SelectTrigger className="glass-input border-border text-foreground h-[36px]">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="glass-panel border-border">
                  {projects.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}
                  {projects.length === 0 && <SelectItem value="default">default</SelectItem>}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-[4px]">
              <Label className="text-[11px] uppercase tracking-wider text-muted-foreground">Dashboard name</Label>
              <Input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="my-imported-dashboard"
                className="glass-input border-border text-foreground text-[13px] h-[36px]"
              />
            </div>
          </div>

          <div className="flex flex-col gap-[4px]">
            <Label className="text-[11px] uppercase tracking-wider text-muted-foreground">Theme tag</Label>
            <Input
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
              placeholder="imported"
              className="glass-input border-border text-foreground text-[13px] h-[36px]"
            />
          </div>

          <div className="flex flex-col gap-[4px]">
            <Label className="text-[11px] uppercase tracking-wider text-muted-foreground">
              {format.toUpperCase()} source
              <span className="ml-[6px] normal-case text-muted-foreground/70 tracking-normal">
                (paste, or drop a file anywhere on the field)
              </span>
            </Label>
            <Textarea
              ref={dropRef}
              value={source}
              onChange={(e) => setSource(e.target.value)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={onDrop}
              placeholder={format === 'json' ? '{\n  "title": "...",\n  "dataSources": { ... },\n  "visualizations": { ... }\n}' : '<dashboard version="2" theme="dark">\n  <label>...</label>\n  <definition><![CDATA[ { ... } ]]></definition>\n</dashboard>'}
              className="glass-input border-border text-foreground text-[12px] font-mono placeholder:text-muted-foreground min-h-[260px] resize-y"
              spellCheck={false}
            />
          </div>

          {err && (
            <div className="rounded-md bg-red-500/[0.08] border border-red-500/20 px-[12px] py-[8px] text-[12px] text-red-300">
              {err}
            </div>
          )}

          <div className="flex justify-end gap-[8px]">
            <Button
              type="button"
              onClick={onClose}
              variant="outline"
              className="text-[13px]"
            >
              Cancel
            </Button>
            <Button
              type="button"
              onClick={handleImport}
              disabled={busy || !source.trim() || !name.trim()}
              className="bg-primary text-primary-foreground hover:bg-primary/80 text-[13px] font-semibold disabled:opacity-50"
            >
              {busy ? 'Importing…' : 'Import'}
            </Button>
          </div>
        </div>
      </motion.div>
    </div>
  )
}
