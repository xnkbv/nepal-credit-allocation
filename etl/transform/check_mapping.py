from pathlib import Path

import pandas as pd

LABELS = Path("docs/credit_labels_found.csv")
MAPPING = Path("docs/credit_category_mapping.csv")

labels = pd.read_csv(LABELS)
mapping = pd.read_csv(MAPPING)

# Join every label found in the Excel files to the mapping.
# indicator=True adds a "_merge" column saying whether each label found a match.
merged = labels.merge(mapping, on=["table", "label_clean"], how="left", indicator=True)
missing = merged[merged["_merge"] == "left_only"]
print(f"{len(labels)} labels found, {len(mapping)} mapping rows, {len(missing)} labels without a mapping")
if len(missing):
    print(missing[["table", "edition", "label_clean"]].to_string(index=False))

# The same NRB label must not be mapped to two different codes
dupes = mapping[mapping.duplicated(["table", "label_clean"], keep=False)]
assert dupes.empty, f"Same label mapped twice:\n{dupes}"

# How many of OUR categories exist in each edition (should be stable)
counts = merged.groupby(["table", "edition"])["category_code"].nunique().unstack()
print("\nDistinct categories per edition:\n", counts.to_string())

# Which categories sit in which group
groups = mapping.drop_duplicates("category_code").groupby(["table", "group_name"])["category_code"]
print("\nGroups:\n", groups.apply(list).to_string())

assert missing.empty, "Some labels have no mapping, add rows to the CSV"
print("\nMapping complete.")