// Links to this repo on GitHub, on the main branch.

const REPO_URL = "https://github.com/David-LiCause/pipeline-factory"

/** The page of a folder, such as `pipelines/clinicaltrials_gov`. */
export function folderUrl(path: string): string {
  return `${REPO_URL}/tree/main/${path}`
}

/** Where a link or image in one of the repo's files leads. `file` is that file's path. Full links stay as they are. */
export function resolveUrl(url: string, file: string, { image = false } = {}): string {
  const root = `${REPO_URL}/${image ? "raw" : "blob"}/main/`
  // A link that starts with / is from the repo's root, as on GitHub.
  const [path, base] = /^\/(?!\/)/.test(url) ? [url.slice(1), root] : [url, root + file]
  return URL.canParse(path, base) ? new URL(path, base).href : url
}
