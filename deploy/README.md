# deploy

五套部署：docker / docker-compose / k8s / helm / systemd + nginx 反代。

```bash
docker compose -f deploy/docker/docker-compose.yml up --build
kubectl apply -k deploy/k8s
helm install delegatium deploy/helm/delegatium
```
所有部署都只暴露只读看板（GET / 与 /healthz），没有写接口。
