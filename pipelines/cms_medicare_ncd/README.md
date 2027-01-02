---
status: building
---

# cms_medicare_ncd

**Proposed by AI, not approved yet.** The owner hasn't been interviewed. Everything marked with a question number, such
as (T1), follows the suggested answer under Open questions.

## Intent

**Purpose:** look up what Medicare covers nationally, and keep a record of how that changes. (Q1)

**Sources:**
- Medicare Coverage Database download from CMS: every National Coverage Determination (NCD), updated about weekly

**Schedule:** Mondays at 12:17 UTC, not turned on yet (I1)

**Business questions:** (Q1)
- Does Medicare cover a given treatment nationally: fully, with limits, or not at all?
- Which national policies are retired?
- Which policies changed since this pipeline launched, and what changed?
- Which policies fall under a given benefit category?

## Data ingest

Downloads CMS's ZIP file, keeps the original, and loads its four tables.

**Business rules** (apply to every table):
- Reload everything when the data has changed, and do nothing when it hasn't
- Stop if one of the four files is missing. Only warn about a new one, and don't load it (I2)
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
  - Stop, and keep the old data, if there are fewer than 300 policies (I3)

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
  - Keep retired policies, and mark them (T1)
  - A policy is retired if its title says "RETIRED", its termination date has passed, or it's NCD 38 (T1)
  - The effective date is when the current version took effect, not when coverage began (T2)
  - Coverage is full, restricted, none or "no national policy". Stop on any other CMS code (T4)
  - "Under review" is CMS's own flag, and doesn't mean a change is coming (T5)
  - Keep the HTML in the policy text (T8)
  - A policy was last updated at the later of CMS's two timestamps (T9)

### mrt__coverage_determination_categories
- **Grain:** one row per policy and benefit category
- **Upstream:** mrt__coverage_determinations, src__ncd_trkg_bnft_xref, src__ncd_bnft_ctgry_ref
- **Downstream:** none
- **Business rules:**
  - Leave out policies with no category. They stay in the main table (T6)
  - A policy counts once under each of its categories, so category counts can't be added up (T7)

### snp__determinations
- **Grain:** one row per saved version of a policy
- **Upstream:** src__ncd_trkg
- **Downstream:** none
- **Business rules:**
  - Save a new version when a policy's facts or text change, even if CMS keeps its version number (T3)
  - When CMS removes a policy, mark its last version as ended and keep it (T3)

## Data export

None. (Q1)

## Open questions

The code already follows each suggestion. T3 is the one to settle before the first prd run.

- **Q1. What should this pipeline answer, and for whom?**
  - **Found:** the Intent above is a guess. Nobody has said who uses the data, or whether it needs an export
  - **Suggested:** keep the four questions above for now, used from a notebook, with no export
- **I1. Should it load every Monday?**
  - **Found:** CMS updated 79 of the 357 policies in 2026, and the load skips data that hasn't changed
  - **Suggested:** yes, weekly
- **I2. Should the load stop if CMS changes the files in the download?**
  - **Found:** it used to stop even for a new file that isn't needed
  - **Suggested:** stop if one of the four is missing, and only warn about a new one
- **I3. How few policies is too few?**
  - **Found:** there are 357. It used to stop only at zero, so a half-empty file would have replaced good data
  - **Suggested:** stop below 300
- **T1. How should retired policies be handled?**
  - **Found:** 41 titles say "RETIRED", but only 12 of those have a termination date. NCD 38 was merged into NCD 57, and
    only its text says so
  - **Suggested:** keep all 42 and mark them as retired
- **T2. What should "effective date" mean?**
  - **Found:** it's the date of the current version. 39 policies share 2023-04-10, a bulk update, and 75 share
    1966-01-01, which looks like a placeholder. All 12 termination dates are before the effective date
  - **Suggested:** call it `version_effective_date`, and don't use it for "covered since"
- **T3. Should old versions be kept? Settle this before the first prd run.**
  - **Found:** CMS only publishes the latest version, so history that isn't saved is lost for good
  - **Suggested:** yes. It's built, because dropping history later is easy and recovering it is impossible. It doesn't
    cover changes to a policy's categories
- **T4. What does coverage level 4 mean?**
  - **Found:** two policies use it (NCD 73 and 368), and CMS doesn't define it. Both texts say there's no national
    policy, so local contractors decide
  - **Suggested:** label it "no national policy"
- **T5. What does "under review" mean?**
  - **Found:** it's true for 171 of 357 policies, 20 of them titled "RETIRED". CMS only says its own office is reviewing
    them
  - **Suggested:** keep it, with a warning
- **T6. What should happen to policies with no benefit category?**
  - **Found:** three have none: adult liver transplants (NCD 70), aprepitant (309) and acupuncture for back pain (373)
  - **Suggested:** leave them out of the categories table only
- **T7. Should a policy count once per category?**
  - **Found:** 99 have more than one. "Routine Costs in Clinical Trials" has 72
  - **Suggested:** yes, one row for each
- **T8. Should the policy text keep its HTML?**
  - **Found:** 355 of 357 policies have HTML in their coverage text, and some hold whole tables
  - **Suggested:** keep it. Add plain text only if people or AI will read it
- **T9. Which unused columns are worth adding?**
  - **Found:** left out today: revision history (255 policies), CMS notice links (210), keywords (162), related policies
    (115) and a lab-test flag (23)
  - **Suggested:** only the last-updated date, which is added. Add others when a business question needs one
