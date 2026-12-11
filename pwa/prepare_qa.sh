#!/usr/bin/env bash
set -euo pipefail

preview=$(realpath -m "$1")
mkdir "$preview"
archive() {
    local commit=$1
    local name=$2
    if ! git cat-file -e "$commit^{commit}" 2>/dev/null; then
        git fetch --no-tags origin "$commit"
    fi
    mkdir "$preview/$name"
    git archive "$commit" | tar -x -C "$preview/$name"
}
archive fb7c423b0e96e3fc98919021ea9b7b836d78d066 old79
archive 12855a3cce59fcdcc275b10d2334fcbbc9c5b61e old80
archive d6e63e82249f4decdc08f48302aeddff7bcb0faa old82
archive d89803cb8c29de48a4970af1404baccf4ef5497a source-c2
archive b4ca55dbb70ac2fdb8ef5607ae7917fdfa88da39 source-c3

c2="$preview/v0.2.81-candidate.2"
c3="$preview/v0.2.81-candidate.3"
candidate="$preview/v0.2.83-candidate.1"
python "$preview/source-c2/pwa/build.py" "$preview/source-c2" "$c2" --legacy79 "$preview/old79"
python "$preview/source-c3/pwa/build.py" "$preview/source-c3" "$c3" --legacy79 "$preview/old79" --previous "$c2"
sha256sum --check <<EOF
f4ee76c72001872e64210b7a44e6a0608bf294df7caa246821e7626ffac46023  $c2/pwa-release-manifest.json
b2911139ee175b4139fe3622d526c5d35faf667a885d0bad163e76edf8e94574  $c2/service-worker.js
0a36f1108692225223a5a702fd60f194ffc027d559e8813ae749ede80562d88f  $c3/pwa-release-manifest.json
8adfcd3fa8a90c7601d6af3d0b7940e805c06ad86b0a4bb66a27e8560694855d  $c3/service-worker.js
EOF
legacy=(--legacy79 "$preview/old79" --legacy80 "$preview/old80")
python pwa/build.py . "$candidate" "${legacy[@]}" --previous "$c3"
sha256sum --check <<EOF
d07dabd04e02357002be519e5e5950f429b7b6d2bfdb6f1c7aa2636adeae5e0e  $candidate/pwa-release-manifest.json
9277afcc14aedb421c52b3bc42a52649cc5b89d12872e0ba4877cee8c071a3aa  $candidate/service-worker.js
EOF
python pwa/build.py . "$candidate-qa-next" "${legacy[@]}" --previous "$candidate" \
    --release v0.2.83-candidate.1-qa-next --version 0.2.83-candidate.1-qa-next --url-version 0284
