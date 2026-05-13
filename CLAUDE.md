# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Does

A proof-of-concept that demonstrates dynamic Docker image building and Kubernetes deployment via a REST API. The Python FastAPI app runs inside Kubernetes with a ServiceAccount, uses **Kaniko** to build images from Git source (without a Docker daemon), pushes them to a registry, then creates Deployment + Service + Ingress resources — all via the Kubernetes Python client.

## Running the API Locally (outside Kubernetes)

The app expects in-cluster auth. For local dev, set `KUBECONFIG` or use `config.load_kube_config()` instead of `config.load_incluster_config()` in `agent/agent.py`.

```bash
pip install -r agent/requirements.txt
uvicorn agent:app --reload --port 8000
```

## Deploying to Kubernetes

Apply manifests in order — RBAC must exist before the deployment:

```bash
kubectl apply -f k8s_manifests/01_service_account.yaml
kubectl apply -f k8s_manifests/02_cluster_role.yaml
kubectl apply -f k8s_manifests/03_cluster_role_binding.yaml
kubectl apply -f k8s_manifests/04_deployment_api.yaml
kubectl apply -f k8s_manifests/05_service.yaml
kubectl apply -f k8s_manifests/06_ingress.yaml
```

The API pod uses `imagePullPolicy: Never`, so the image must be built and loaded into the cluster nodes before deploying:

```bash
docker build -t poc-sa:latest agent/
```

## API Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/pod/list` | GET | List pods in `default` namespace |
| `/pod/nginx` | POST | Create a single Nginx pod |
| `/image/nginx` | POST | Full pipeline: Kaniko build → Deployment + Service + Ingress |

## Architecture

- **`agent/agent.py`**: All application logic. Uses `kubernetes` Python client with in-cluster auth. The `/image/nginx` endpoint chains: create Kaniko Job → wait → create Deployment → Service → Ingress.
- **`k8s_manifests/`**: Numbered YAML files applied in order. ServiceAccount `pod-native-sa` is bound to ClusterRole `pod-native-cr`, which grants broad permissions (pods, deployments, services, jobs, ingresses, batch, autoscaling).
- **Kaniko Job**: Pulls source from `https://github.com/juan-velasco/poc_kaniko.git`, pushes built image to `docker.iti.upv.es/jvelasco/poc_kaniko_images:latest`. Requires a `regcred` secret pre-existing in the cluster for registry auth. TTL set to 300s for automatic cleanup.

## Key External Dependencies

- **Registry**: `docker.iti.upv.es` (internal ITI registry) — requires `regcred` secret in the cluster
- **Kaniko image**: `gcr.io/kaniko-project/executor:debug`
- **Source repo for builds**: `https://github.com/juan-velasco/poc_kaniko.git`
- **Ingress controller**: nginx (manifests assume nginx IngressClass)
- **Ingress host**: `hello-world.example` (add to `/etc/hosts` for local testing)
