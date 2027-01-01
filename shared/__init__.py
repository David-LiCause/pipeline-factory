"""Code used by every pipeline. Changes here affect all of them."""

import os

# Use the standard Cloud Storage client. The experimental one also reads the bucket's own settings,
# but the service account only has access to the files. Set here because it must come before gcsfs
# is imported.
os.environ.setdefault("GCSFS_EXPERIMENTAL_ZB_HNS_SUPPORT", "false")
