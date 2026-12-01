### Multi-Node Kubernetes Cluster & Ingress Foundation
-  To simulate a production multi-node Kubernetes topology locally within hardware constraints, a three-node cluster (taskflow) was provisioned using Kubernetes 
-  The cluster configuration (cluster/kind-config.yaml) defines one control-plane node and two dedicated worker nodes (taskflow-worker and taskflow-worker2) to enable workload distribution, pod anti-affinity, and high-availability testing.   
-  To route external HTTP/HTTPS traffic into the cluster, host ports 80 and 443 were mapped to the control-plane node alongside a kubeadm initialization patch applying the ingress-ready=true node label. The Kind-patched NGINX Ingress Controller was then deployed in the ingress-nginx namespace and pinned to the control-plane node via nodeSelector. 

![alt text](assets/f1.png)
*Figure 1: Three-node Kind cluster status and NGINX Ingress Controller scheduled on the ingress-ready control-plane node.*

### Environment Isolation & TLS Termination
To enforce environment isolation, dedicated namespaces dev and prd    were created. Rather than transmitting unencrypted traffic, TLS termination was configured at the Ingress layer using a 2048-bit RSA self signed wildcard certificate (CN=*.taskflow.local) with Subject Alternative Names (*.taskflow.local and taskflow.local). The certificate and private key were stored as native Kubernetes kubernetes.io/tls Secrets (taskflow-tls) in both namespaces, enabling encrypted HTTPS routing across all platform subdomains (app, api, grafana, argocd, and jenkins).

![alt text](assets/f2.png)
*Figure 2: Verification of isolated environment namespaces, wildcard TLS certificate SANs and Kubernetes TLS Secrets.*

### Core Stateful Data Tier (PostgreSQL StatefulSet & Redis)

To provide reliable data persistence and low-latency caching for the TaskFlow microservice the core backing stores were deployed into the dev namespace (charts/taskflow-platform/templates/core-stores.yaml): 
1.  PostgreSQL StatefulSet (postgres-0): Deployed as a Kubernetes StatefulSet (postgres:16-alpine) paired with a headless Service (clusterIP: None) for stable network identity and DNS resolution (postgres:5432). Rather than using ephemeral container storage, the StatefulSet defines a volumeClaimTemplates specification requesting 2Gi of ReadWriteOnce storage (pgdata-postgres-0), dynamically binding a PersistentVolumeClaim backed by the cluster's default StorageClass so relational data survives pod restarts and rescheduling. Database credentials (POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB) are injected securely via a Kubernetes Secret (postgres-secret).

2.  Rdis Cache & Rate-Limit Store (redis): Deployed as a lightweight Deployment (redis:7-alpine) exposed internally on port 6379 to handle API gateway rate-limiting counters and session/analytics caching.Resource Governance: Explicit CPU and memory requests and limits were configured on both workloads (100m CPU / 256Mi–512Mi RAM for PostgreSQL; 50m CPU / 64Mi–128Mi RAM for Redis) to prevent resource starvation on the worker nodes.

![alt text](assets/f3.png)
*Figure 3: Deployment of the PostgreSQL StatefulSet, dynamically bound PersistentVolumeClaim, Redis instance, and Kubernetes Secrets in the dev namespace.*

### Core MVP Microservices & Shared Observability Factory

-  To maintain architectural consistency across all Python microservices, a shared FastAPI bootstrap factory (services/_shared/base_app.py) and a single parameterized multi-stage Dockerfile (services/Dockerfile) were implemented. Every service built on this template automatically exposes standardized /health and /healthz liveness/readiness probes, Prometheus metrics at /metrics, OpenTelemetry tracing hooks, and structured JSON logging.

-  Using this shared template, the core Tier-A MVP services were containerized (taskflow/<service>:0.1.0), loaded directly into the local Kind cluster nodes via kind load docker-image, and deployed into the dev namespace:

1.  ```auth-service``` : Authenticates user credentials and issues signed HS256 JSON Web Tokens (JWT) with an 8-hour expiration window.
2.  ```user-service & list-service``` : Manage user profile metadata and task list groupings.
3. ```task-service```: Provides full task CRUD operations (GET /tasks, POST /tasks, PATCH /tasks/{id}/complete), initializing its schema (tasks table) at startup and persisting records directly to the postgres-0 StatefulSet.
4. ```api-gateway```: Acts as the unified backend entry point, enforcing Redis-backed sliding-window rate limiting (300 requests/minute per client IP), validating Bearer JWT signatures for all protected routes, handling cross-origin resource sharing (CORS) policies for [https://app.taskflow.local](https://app.taskflow.local), and proxying requests to internal ClusterIP services.

- The user interface (web-frontend) was built as a lightweight single-page web application served by nginx:1.27-alpine, featuring distinct client-side views for authentication (#login) and task management (#tasks) with localStorage session persistence and priority/status filtering. Following the Kubernetes sidecar pattern, the web-frontend pod bundles an nginx/nginx-prometheus-exporter:1.4.0 sidecar container scraping NGINX stub_status on 127.0.0.1:80 and exposing Prometheus metrics on port 9113.

- Kubernetes Ingress resource (taskflow-mvp-ingress) was configured using the nginx IngressClass and the taskflow-tls wildcard Secret to terminate HTTPS traffic for both [https://app.taskflow.local](https://app.taskflow.local) (routed to web-frontend:80) and [https://api.taskflow.local](https://api.taskflow.local) (routed to api-gateway:8000).

![alt text](assets/f4.png)
*Figure 4: Core MVP microservices, sidecar-enabled frontend, ClusterIP services, and TLS Ingress deployed in the dev namespace.*

![alt text](assets/f5.png)
*Figure 5: TaskFlow authentication interface served over HTTPS via NGINX Ingress*

![alt text](assets/f6.png)
*Figure 6: Authenticated TaskFlow workspace demonstrating JWT authorization, task creation, priority tagging, and PostgreSQL persistence.*

### Event-Driven Infrastructure, Object Storage & etcd Service Registry

-   To support asynchronous inter-service communication, binary file attachments, and dynamic service discovery, three additional infrastructure components were deployed into the dev namespace (charts/taskflow-platform/templates/phase3-infra.yaml):

1. NATS Message Broker (nats:2.10): Deployed as the central asynchronous event bus on client port 4222 with HTTP monitoring enabled on port 8222 (/healthz and /varz).
2. S3-Compatible Object Storage (minio service backed by chrislusf/seaweedfs & minio-pvc): Provisioned on port 9000 with a bound 2Gi ReadWriteOnce (RWO) PersistentVolumeClaim (minio-pvc) and a Recreate deployment strategy to prevent multi-attach volume locks during pod rollouts. (Note: SeaweedFS S3 was substituted for the upstream MinIO container image due to upstream registry deprecations, preserving 100% Amazon S3 API compatibility for the minio Python SDK.)
3. Distributed Service Registry (etcd:v3.5.16): Deployed on port 2379 (http://etcd:2379). The shared FastAPI bootstrap factory (services/_shared/base_app.py) was updated with an asynchronous startup lifespan hook (register_in_etcd()) that writes each active microservice's endpoint metadata and /healthz path into /services/<service-name>/<pod-ip> via the etcd v3 HTTP KV API.

![alt text](assets/f7.png)
*Figure 7: Complete 15-microservice deployment, backing infrastructure (PostgreSQL, Redis, NATS, S3/MinIO, etcd), and bound PersistentVolumeClaims in the dev namespace.*

![alt text](assets/f8.png)
*Figure 8: Active microservice endpoints dynamically registered in etcd on startup via the shared FastAPI lifespan hook.*

![alt text](assets/f9.png)
*Figure 9: Authenticated TaskFlow workspace demonstrating task management, status filtering, and S3-backed file attachments.*

### Helm Library & Umbrella Chart Architecture

To eliminate YAML duplication across all 15 TaskFlow microservices and standardize release lifecycle management, the deployment manifests were refactored into a modular three-chart Helm hierarchy:

1. Shared Library Chart (charts/taskflow-common): Implemented as a reusable Helm library chart (type: library, version: 0.1.0) defining parameterized templates for Service (_service.tpl), Deployment (_deployment.tpl), PodDisruptionBudget (_pdb.tpl), HorizontalPodAutoscaler (_hpa.tpl), and ServiceMonitor (_servicemonitor.tpl). Every microservice deployment inherits standardized environment variables (DATABASE_URL, REDIS_URL, NATS_URL, ETCD_URL, MINIO_ENDPOINT, POD_IP), HTTP readiness and liveness probes (/healthz), and container CPU/memory resource limits.
2. Platform Infrastructure Chart (charts/taskflow-platform): Encapsulates the stateful backing stores (postgres-0, redis, nats, minio/SeaweedFS, and etcd).
3. Application Umbrella Chart (charts/taskflow): Declares taskflow-common as a local dependency (file://../taskflow-common) and iterates across all 15 microservices (web-frontend and the 14 Python FastAPI services) configured in values.yaml, alongside a unified NGINX Ingress resource (taskflow-ingress) enforcing TLS termination (taskflow-tls), rate limiting (50 RPS), and host-based routing for app.taskflow.local and api.taskflow.local.

![alt text](assets/f10.png)
*Figure 10: Validation of the modular Helm charts (helm lint) and environment-specific Kustomize overlays (dev vs. prod).*

![alt text](assets/f11.png)
*Figure 11: Verification of Helm release lifecycle history (install, upgrade, rollback) and healthy 15-microservice deployment in the dev namespace.*