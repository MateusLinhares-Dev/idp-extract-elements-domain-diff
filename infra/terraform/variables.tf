variable "aws_region" {
  type    = string
  default = "sa-east-1"
}

variable "aws_profile" {
  description = "Perfil do AWS SSO (aws sso login --profile ...)"
  type        = string
}

variable "project" {
  type    = string
  default = "edge-idp"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "vpc_id" {
  description = "VPC existente"
  type        = string
}

variable "private_subnet_ids" {
  description = "Subnets privadas COM saída por NAT (as Lambdas chamam SE Suite, Bedrock e Secrets Manager)"
  type        = list(string)
}

variable "lambda_zip_path" {
  description = "Gerado por: poetry run task package"
  type        = string
  default     = "../../build/lambda.zip"
}

variable "lambda_runtime" {
  type    = string
  default = "python3.14"
}

variable "api_memory_mb" {
  type    = number
  default = 512
}

variable "worker_memory_mb" {
  type    = number
  default = 1024
}

variable "worker_timeout_seconds" {
  type    = number
  default = 300
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "alarm_emails" {
  description = "E-mails que recebem os alarmes (confirmar a inscrição no e-mail)"
  type        = list(string)
  default     = []
}

variable "redis_node_type" {
  type    = string
  default = "cache.t4g.micro"
}

variable "app_env" {
  description = "Variáveis não secretas da aplicação (SE_*, SGS_*, BEDROCK_*). Segredos vão no Secrets Manager."
  type        = map(string)
  default     = {}
}
