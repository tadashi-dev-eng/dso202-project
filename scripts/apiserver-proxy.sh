#!/usr/bin/env bash
# scripts/apiserver-proxy.sh -- TaskFlow (DSO202 final project)
#
# kind publishes the API server on a random high host port chosen when the
# cluster was created (60298 here). After a Windows reboot, Hyper-V may
# reserve a port range that contains it (`netsh int ipv4 show
# excludedportrange protocol=tcp`); Docker then silently fails to publish
# the port and kubectl gets "connection refused". A published port of a
# running container cannot be changed, so instead of recreating the cluster
# this starts a tiny socat container on the kind network that forwards
# 127.0.0.1:6443 to the control plane, and points kubeconfig at it.
# (The API server certificate already includes 127.0.0.1.)
#
#   bash scripts/apiserver-proxy.sh          # idempotent
set -euo pipefail
PORT="${PORT:-6443}"
docker rm -f taskflow-apiserver-proxy >/dev/null 2>&1 || true
docker run -d --name taskflow-apiserver-proxy --network kind --restart unless-stopped \
  -p "127.0.0.1:${PORT}:6443" alpine/socat:latest \
  "tcp-listen:6443,fork,reuseaddr" "tcp-connect:taskflow-control-plane:6443" >/dev/null
kubectl config set-cluster kind-taskflow --server="https://127.0.0.1:${PORT}" >/dev/null
kubectl get nodes
