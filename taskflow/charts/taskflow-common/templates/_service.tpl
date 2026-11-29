{{- define "taskflow-common.service" -}}
apiVersion: v1
kind: Service
metadata:
  name: {{ .name }}
  labels:
    app: {{ .name }}
    app.kubernetes.io/part-of: taskflow
spec:
  selector:
    app: {{ .name }}
  ports:
    - name: http
      port: {{ .port | default 8000 }}
      targetPort: {{ .targetPort | default (.port | default 8000) }}
{{- end -}}
