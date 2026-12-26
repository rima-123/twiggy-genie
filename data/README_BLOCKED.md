# Dataset download was blocked in the build environment

The official dataset was not downloadable from inside the environment this project was first
built in:

```
curl -sS -L -o twiggy_genie_v1.zip \
  "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip"
# curl: (56) CONNECT tunnel failed, response 403
# [agent-proxy] host not on allowed list: d2ufls9ug2ki79.cloudfront.net:443
```

A follow-up attempt via an HTTP-fetch tool was separately denied for the same reason.

**Update: the dataset was supplied directly instead** (its extracted contents --
`restaurants.json`, `dishes.json`, `intents.json`, the CSV variants, and the dataset's own
`DATASET_README.md`) and is now the live dataset, loaded by `core/load_dataset.py`. This file is
kept only as a record of what was tried and why it didn't work in that environment; it is no
longer a current blocker for this project.
