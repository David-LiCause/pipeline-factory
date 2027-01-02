// The button under a detail page's description: opens the record's folder on the public repo's main branch.

import { RiGithubFill } from "@remixicon/react"

import { Button } from "@/components/ui"
import { folderUrl } from "@/lib/github"

/** `path` is the folder from the repo root, such as `pipelines/clinicaltrials_gov`. */
export function GitHubLink({ path }: { path: string }) {
  return (
    <Button asChild variant="secondary" className="mt-5 gap-2">
      <a href={folderUrl(path)} target="_blank" rel="noreferrer">
        <RiGithubFill className="size-4 shrink-0" aria-hidden="true" />
        <span>
          View on GitHub<span className="sr-only">: {path} (opens in a new tab)</span>
        </span>
      </a>
    </Button>
  )
}
