{{- define "taskflow-common.deployment" -}}
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .name }}
  labels:
    app: {{ .name }}
    app.kubernetes.io/part-of: taskflow
spec:
  replicas: {{ .replicas | default 1 }}
  selector:
    matchLabels:
      app: {{ .name }}
  template:
    metadata:
      labels:
        app: {{ .name }}
        app.kubernetes.io/part-of: taskflow
    spec:
      containers:
        - name: {{ .name }}
          image: "{{ .image }}:{{ .tag | default "0.1.0" }}"
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: {{ .targetPort | default (.port | default 8000) }}
          env:
            - name: SERVICE_NAME
              value: "{{ .name }}"
            - name: DATABASE_URL
              value: "postgresql://taskflow:taskflow123@postgres:5432/taskflow"
            - name: REDIS_URL
              value: "redis://redis:6379/0"
            - name: NATS_URL
              value: "nats://nats:4222"
            - name: ETCD_URL
              value: "http://etcd:2379"
            - name: MINIO_ENDPOINT
              value: "minio:9000"
            - name: JWT_SECRET
              value: "supersecret-dev-jwt-key"
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
          readinessProbe:
            httpGet:
              path: {{ .healthPath | default "/healthz" }}
              port: {{ .targetPort | default (.port | default 8000) }}
            initialDelaySeconds: 3
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: {{ .healthPath | default "/healthz" }}
              port: {{ .targetPort | default (.port | default 8000) }}
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: {{ .cpuRequest | default "30m" }}
              memory: {{ .memRequest | default "64Mi" }}
            limits:
              memory: {{ .memLimit | default "160Mi" }}
{{- end -}}
