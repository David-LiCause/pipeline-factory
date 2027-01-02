---
status: built
---

# cms_medicare_ncd

## Intent

**Purpose:** look up what Medicare covers nationally, and keep a record of how that changes.

**Sources:**
- Medicare Coverage Database download from CMS: every National Coverage Determination (NCD), updated about weekly

**Schedule:** Mondays at 12:17 UTC, not turned on yet

**Business questions:**
- Does Medicare cover a given treatment nationally: fully, with limits, or not at all?
- Which national policies are retired?
- Which policies changed since this pipeline launched, and what changed?
- Which policies fall under a given benefit category?

## Data ingest

Downloads CMS's ZIP file, keeps the original, and loads its four tables.

**Business rules** (apply to every table):
- Reload everything when the data has changed, and do nothing when it hasn't
- Stop if one of the four files is missing. Only warn about a new one, and don't load it
- Stop, and keep the old data, if a table is empty
- Warn if CMS hasn't updated any policy for 90 days

**Limits of the source:**
- It only has each policy's latest version, so history starts at the first prd run
- It has no billing codes and no local policies

### src__ncd_trkg
- **Grain:** one row per policy, its latest version
- **Upstream:** CMS policy file
- **Downstream:** mrt__coverage_determinations, snp__determinations
- **Business rules:**
  - Stop, and keep the old data, if there are fewer than 300 policies

### src__ncd_trkg_bnft_xref
- **Grain:** one row per policy version and benefit category
- **Upstream:** CMS policy categories file
- **Downstream:** mrt__coverage_determination_categories
- **Business rules:** none beyond the above

### src__ncd_bnft_ctgry_ref
- **Grain:** one row per benefit category
- **Upstream:** CMS benefit category list
- **Downstream:** mrt__coverage_determination_categories
- **Business rules:** none beyond the above

### src__ncd_pblctn_ref
- **Grain:** one row per CMS manual
- **Upstream:** CMS manual list
- **Downstream:** mrt__coverage_determinations
- **Business rules:** none beyond the above

## Data transform

Turns CMS's files into one table of policies and one of their categories, and saves every version seen.

**Business rules** (apply to every model):
- Use the latest version of each policy
- Blank text and dates are empty, not ""

### mrt__coverage_determinations
- **Grain:** one row per policy
- **Upstream:** src__ncd_trkg, src__ncd_pblctn_ref
- **Downstream:** mrt__coverage_determination_categories
- **Business rules:**
  - Keep retired policies, and mark them
  - A policy is retired if its title says "RETIRED", its termination date has passed, or it's NCD 38
  - The effective date is when the current version took effect, not when coverage began
  - Coverage is full, restricted, none or "no national policy". Stop on any other CMS code
  - "Under review" is CMS's own flag, and doesn't mean a change is coming
  - Keep the HTML in the policy text
  - A policy was last updated at the later of CMS's two timestamps
  - Leave out the revision history, CMS notice links, keywords, related policies and lab-test flag

### mrt__coverage_determination_categories
- **Grain:** one row per policy and benefit category
- **Upstream:** mrt__coverage_determinations, src__ncd_trkg_bnft_xref, src__ncd_bnft_ctgry_ref
- **Downstream:** none
- **Business rules:**
  - Leave out policies with no category. They stay in the main table
  - A policy counts once under each of its categories, so category counts can't be added up

### snp__determinations
- **Grain:** one row per saved version of a policy
- **Upstream:** src__ncd_trkg
- **Downstream:** none
- **Business rules:**
  - Save a new version when a policy's facts or text change, even if CMS keeps its version number
  - When CMS removes a policy, mark its last version as ended and keep it
  - Don't save changes to a policy's categories

## Data export

None.
