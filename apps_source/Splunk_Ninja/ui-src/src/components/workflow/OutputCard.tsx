import { useState } from 'react'
import { Copy, Check } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { DeployButton } from './DeployButton'

interface OutputCardProps {
  files: string[]
}

export function OutputCard({ files }: OutputCardProps) {
  // Track "copied" state per file path
  const [copiedFile, setCopiedFile] = useState<string | null>(null)

  async function handleCopy(filePath: string) {
    await navigator.clipboard.writeText(filePath)
    setCopiedFile(filePath)
    setTimeout(() => setCopiedFile(null), 2000)
  }

  // Find JSON dashboard file for deploy button
  const jsonFile = files.find((f) => f.endsWith('.json'))

  return (
    <Card className="glass-panel">
      <CardHeader className="pb-[8px]">
        <CardTitle className="text-[14px] font-semibold text-foreground">
          Output
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col gap-[4px]">
          {files.map((filePath) => (
            <div
              key={filePath}
              className="flex items-center justify-between py-[4px]"
            >
              <span className="text-[13px] font-mono text-foreground truncate mr-[8px]">
                {filePath}
              </span>
              <div className="relative flex-shrink-0">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => { void handleCopy(filePath) }}
                  className="text-muted-foreground hover:text-foreground h-[28px] px-[8px]"
                  title={copiedFile === filePath ? 'Copied!' : 'Copy path'}
                >
                  {copiedFile === filePath ? (
                    <>
                      <Check className="h-[14px] w-[14px] text-[var(--color-status-connected)]" />
                      <span className="text-[12px] ml-[4px] text-[var(--color-status-connected)]">Copied!</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-[14px] w-[14px]" />
                      <span className="text-[12px] ml-[4px]">Copy path</span>
                    </>
                  )}
                </Button>
              </div>
            </div>
          ))}
        </div>

        {jsonFile && (
          <div className="mt-[16px]">
            <DeployButton jsonFile={jsonFile} />
          </div>
        )}
      </CardContent>
    </Card>
  )
}
