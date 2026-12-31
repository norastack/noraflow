#!/usr/bin/env python3
"""Render standalone PR/main checks. The protected runner only uses pinned, trusted policy and binary sources."""
import argparse
from pathlib import Path

BASE = '''name: NoraFlow delivery
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
permissions:
  contents: read
env:
  OPENSPEC_TELEMETRY: "0"
  GOWORK: "off"
jobs:
  evidence:
    name: NoraFlow evidence
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Validate trusted policy pin
        env:
          PIN: ${{ vars.NORAFLOW_POLICY_SHA }}
        run: '[[ "$PIN" =~ ^[0-9a-f]{40}$ ]] || { echo "Configure NORAFLOW_POLICY_SHA"; exit 1; }'
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          repository: norastack/noraflow
          ref: ${{ vars.NORAFLOW_POLICY_SHA }}
          path: policy
          persist-credentials: false
          ssh-key: ${{ secrets.NORAFLOW_REPO_SSH_KEY }}
      - name: Install verifier prerequisites
        run: |
          python3 -m venv "$RUNNER_TEMP/flow"
          "$RUNNER_TEMP/flow/bin/pip" install PyYAML==6.0.2
          echo "$RUNNER_TEMP/flow/bin" >> "$GITHUB_PATH"
          npm install --global @fission-ai/openspec@2.2.0
'''
GO = '''      - name: Validate trusted Invar pin
        env:
          PIN: ${{ vars.INVAR_GRAPH_SHA }}
        run: '[[ "$PIN" =~ ^[0-9a-f]{40}$ ]] || { echo "Configure INVAR_GRAPH_SHA"; exit 1; }'
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          repository: norastack/invar
          ref: ${{ vars.INVAR_GRAPH_SHA }}
          path: verifier
          persist-credentials: false
          ssh-key: ${{ secrets.INVAR_REPO_SSH_KEY }}
      - uses: actions/setup-go@v5
        with:
          go-version: '1.27.5'
          cache: false
      - name: Build pinned verifier before loading candidate
        working-directory: verifier
        run: |
          go build -mod=readonly -trimpath -o "$RUNNER_TEMP/flow/bin/invar" ./cmd/invar
          "$RUNNER_TEMP/flow/bin/invar" codemap semantics --help
'''
CHECKOUT = '''      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          path: candidate
          fetch-depth: 0
          persist-credentials: false
'''
DEPS = '''      - name: Prepare read-only module cache
        working-directory: candidate
        run: go list -mod=readonly -deps -test ./... >/dev/null
'''
VERIFY = '''      - name: Check exact candidate and PRD evidence
        working-directory: candidate
        env:
          PROJECT: ${{ github.event.repository.name }}
          BASE: ${{ github.event.pull_request.base.sha || github.event.before }}
        run: |
          python3 -I -B ../policy/scripts/verify-delivery.py --project "$PROJECT" --base "$BASE"'''


def workflow(go):
    return BASE + (GO if go else '') + CHECKOUT + (DEPS if go else '') + VERIFY + (' --go-map' if go else '') + '\n'


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--go-map',action='store_true')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    target=args.root/'.github/workflows/noraflow.yml'
    expected=workflow(args.go_map)
    if target.exists() or args.check:
        if not target.is_file() or target.is_symlink() or target.read_text()!=expected:
            p.error('missing or different workflow: '+str(target))
    else:
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x') as out:
            out.write(expected)
