{{- define "ecommerce-api.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "ecommerce-api.namespace" -}}
{{- $ns := default .Release.Namespace .Values.namespace -}}
{{- if not (has $ns .Values.allowedNamespaces) -}}
{{- fail (printf "namespace %q is not an allowed demo namespace %v" $ns .Values.allowedNamespaces) -}}
{{- end -}}
{{- $ns -}}
{{- end -}}

{{- define "ecommerce-api.selectorLabels" -}}
app.kubernetes.io/name: {{ include "ecommerce-api.name" . }}
{{- end -}}

{{- define "ecommerce-api.labels" -}}
{{ include "ecommerce-api.selectorLabels" . }}
app.kubernetes.io/part-of: harness-ecommerce-delivery-demo
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- with .Values.environment }}
demo.harness.io/environment: {{ . }}
{{- end }}
{{- if .Values.simulation }}
demo.harness.io/simulation: "true"
{{- end }}
{{- end -}}

{{- define "ecommerce-api.image" -}}
{{- if .Values.image.full -}}
{{- .Values.image.full -}}
{{- else -}}
{{- printf "%s:%s" .Values.image.repository .Values.image.tag -}}
{{- end -}}
{{- end -}}
