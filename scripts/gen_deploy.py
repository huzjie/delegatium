#!/usr/bin/env python3
"""生成 deploy/ 与 .github/workflows/ 及 pyproject/Makefile 等仓库壳文件。"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def w(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    # ---- deploy/docker ----
    w("deploy/docker/Dockerfile", """FROM python:3.11-slim
WORKDIR /app
COPY . /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
EXPOSE 8080
ENTRYPOINT ["python", "-m", "delegatium"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
""")
    w("deploy/docker/docker-compose.yml", """services:
  delegatium:
    build:
      context: ../..
      dockerfile: deploy/docker/Dockerfile
    ports:
      - "8080:8080"
    read_only: true
    command: serve --host 0.0.0.0 --port 8080
""")
    w("deploy/nginx/delegatium.conf", """server {
    listen 80;
    server_name delegatium.local;
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
    }
}
""")
    w("deploy/systemd/delegatium.service", """[Unit]
Description=delegatium read-only dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/delegatium
ExecStart=/usr/bin/python3 -m delegatium serve --host 127.0.0.1 --port 8080
Restart=on-failure
User=nobody

[Install]
WantedBy=multi-user.target
""")
    w("deploy/systemd/delegatium.env", """DELEGATIUM_PORT=8080
DELEGATIUM_LOG_LEVEL=INFO
""")
    w("deploy/k8s/namespace.yaml", """apiVersion: v1
kind: Namespace
metadata:
  name: delegatium
""")
    w("deploy/k8s/deployment.yaml", """apiVersion: apps/v1
kind: Deployment
metadata:
  name: delegatium
  namespace: delegatium
spec:
  replicas: 1
  selector:
    matchLabels:
      app: delegatium
  template:
    metadata:
      labels:
        app: delegatium
    spec:
      containers:
        - name: delegatium
          image: ghcr.io/huzjie/delegatium:1.0.0
          args: ["serve", "--host", "0.0.0.0", "--port", "8080"]
          ports:
            - containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            runAsNonRoot: true
            runAsUser: 65534
""")
    w("deploy/k8s/service.yaml", """apiVersion: v1
kind: Service
metadata:
  name: delegatium
  namespace: delegatium
spec:
  selector:
    app: delegatium
  ports:
    - port: 80
      targetPort: 8080
""")
    w("deploy/k8s/configmap.yaml", """apiVersion: v1
kind: ConfigMap
metadata:
  name: delegatium-config
  namespace: delegatium
data:
  DELEGATIUM_PORT: "8080"
""")
    w("deploy/k8s/kustomization.yaml", """resources:
  - namespace.yaml
  - configmap.yaml
  - deployment.yaml
  - service.yaml
""")
    w("deploy/k8s/networkpolicy.yaml", """apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: delegatium-readonly
  namespace: delegatium
spec:
  podSelector:
    matchLabels:
      app: delegatium
  policyTypes: ["Ingress"]
  ingress:
    - ports:
        - port: 8080
""")
    w("deploy/helm/delegatium/Chart.yaml", """apiVersion: v2
name: delegatium
description: Agent identity delegation-chain compiler (read-only dashboard)
type: application
version: 0.1.0
appVersion: "1.0.0"
""")
    w("deploy/helm/delegatium/values.yaml", """replicaCount: 1
image:
  repository: ghcr.io/huzjie/delegatium
  tag: "1.0.0"
service:
  port: 8080
""")
    w("deploy/helm/delegatium/templates/_helpers.tpl",
      """{{- define "delegatium.name" -}}delegatium{{- end -}}
{{- define "delegatium.fullname" -}}{{ include "delegatium.name" . }}{{- end -}}
""")
    w("deploy/helm/delegatium/templates/deployment.yaml", """apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "delegatium.fullname" . }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: delegatium
  template:
    metadata:
      labels:
        app: delegatium
    spec:
      containers:
        - name: delegatium
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          args: ["serve", "--host", "0.0.0.0", "--port", "{{ .Values.service.port }}"]
          ports:
            - containerPort: {{ .Values.service.port }}
""")
    w("deploy/helm/delegatium/templates/service.yaml", """apiVersion: v1
kind: Service
metadata:
  name: {{ include "delegatium.fullname" . }}
spec:
  selector:
    app: delegatium
  ports:
    - port: {{ .Values.service.port }}
      targetPort: {{ .Values.service.port }}
""")
    w("deploy/helm/delegatium/templates/pvc.yaml", """apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: {{ include "delegatium.fullname" . }}-data
spec:
  accessModes: ["ReadWriteOnce"]
  resources:
    requests:
      storage: 1Gi
""")
    w("deploy/README.md", """# deploy

五套部署：docker / docker-compose / k8s / helm / systemd + nginx 反代。

```bash
docker compose -f deploy/docker/docker-compose.yml up --build
kubectl apply -k deploy/k8s
helm install delegatium deploy/helm/delegatium
```
所有部署都只暴露只读看板（GET / 与 /healthz），没有写接口。
""")

    # ---- .github/workflows ----
    w(".github/workflows/ci.yml", """name: ci
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: unittest
        run: python -m unittest discover -s tests -q
      - name: doctor
        run: python -m delegatium doctor
      - name: gates
        run: python tools/check_deps.py && python tools/check_layers.py && python tools/check_corpus.py
      - name: examples
        run: python scripts/run_examples.py
""")
    w(".github/workflows/lint.yml", """name: lint
on: [push, pull_request]
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: python -m compileall -q delegatium tools scripts
""")
    w(".github/workflows/docs.yml", """name: docs
on: [push]
jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: python tools/check_docs.py && python tools/check_claims.py
""")
    w(".github/workflows/release.yml", """name: release
on:
  push:
    tags: ["v*"]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: python scripts/verify_all.py --fast
""")
    w(".github/workflows/nightly.yml", """name: nightly
on:
  schedule:
    - cron: "0 2 * * *"
jobs:
  nightly:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: python scripts/verify_all.py --fast
""")

    # ---- 仓库壳文件 ----
    w("pyproject.toml", """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "delegatium"
version = "1.0.0"
description = "Agent identity delegation-chain compiler: signed capability grants, attenuation, four-value verdicts, hash-chain ledger"
readme = "README.md"
requires-python = ">=3.9"
license = { text = "MIT" }
authors = [{ name = "delegatium contributors" }]
keywords = [
  "agent-identity",
  "delegation",
  "capability",
  "oauth",
  "confused-deputy",
  "zero-dependency",
]
classifiers = [
  "Programming Language :: Python :: 3",
  "Programming Language :: Python :: 3.9",
  "Programming Language :: Python :: 3.10",
  "Programming Language :: Python :: 3.11",
  "Programming Language :: Python :: 3.12",
  "License :: OSI Approved :: MIT License",
  "Operating System :: OS Independent",
  "Topic :: Security",
]

[project.scripts]
delegatium = "delegatium.cli:main"

[project.urls]
Homepage = "https://github.com/huzjie/delegatium"
Issues = "https://github.com/huzjie/delegatium/issues"

[tool.setuptools.packages.find]
include = ["delegatium*"]

[tool.setuptools.package-data]
delegatium = ["*.json", "*.md"]
""")
    w("Makefile", """PY ?= python

doctor:
	$(PY) -m delegatium doctor

simulate:
	$(PY) -m delegatium simulate

test:
	$(PY) -m unittest discover -s tests -q

examples:
	$(PY) scripts/run_examples.py

gates:
	$(PY) scripts/verify_all.py --fast

verify:
	$(PY) scripts/verify_all.py

claims:
	$(PY) scripts/bump_claims.py

serve:
	$(PY) -m delegatium serve --port 8080

.PHONY: doctor simulate test examples gates verify claims serve
""")
    w("LICENSE", """MIT License

Copyright (c) 2026 delegatium contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
""")
    w(".gitignore", """__pycache__/
*.pyc
.pytest_cache/
*.egg-info/
dist/
build/
data/cache/
data/logs/
""")
    w("CHANGELOG.md", """# CHANGELOG

## 1.0.0 (2026-12-28)

- 初始版本：委派链条 parser / verifier / 衰减（caps covers + depth + budget + time）
- 授权层：四值结论 ALLOW/ASK/DENY/ERROR、混淆代理检测、预算账本
- 审计：哈希链账本、内容寻址对象库、会话关联
- 策略层：JSON 规则表 + 条件白名单 + 默认 deny
- 运行时：管线（授权 + 记账 + 对象库）、6 场景模拟
- 报告：text / md / json / html + 只读看板
- 工程：40+ 模块、123 单测、25 语料（3 文件）、7 预设、5 schema、24 示例、
  25 ADR、10 门禁、五套部署、5 个 workflow、doctor 36 项自检
""")
    w("CONTRIBUTING.md", """# CONTRIBUTING

- 改动先跑 `python -m unittest discover -s tests -q` 与 `python scripts/verify_all.py --fast`
- 规则/预设改动必须过 `check_presets` 与 `check_schema`
- 加能力或条件键时同步补语料与单测
- 改文档里的数字后跑 `python scripts/bump_claims.py`
""")
    w("SECURITY.md", """# SECURITY

- 密钥由 keyring 注入，不落盘；`derive_key` 只用于演示与测试
- 看板默认只读：没有写接口，任何 POST → 405
- 哈希链账本 + 内容寻址对象库：读出即校验，篡改抛 ObjectTampered
- 报告 HTML 全字段 html.escape
- 发现漏洞请通过 issue 私密渠道报告
""")
    print("deploy + workflows + shell files written")


if __name__ == "__main__":
    main()
