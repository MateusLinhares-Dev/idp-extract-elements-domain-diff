resource "aws_secretsmanager_secret" "app" {
  name                    = "${local.name}/app"
  description             = "Segredos do EDGE IDP (AUTH_SECRET, AUTH_ADMIN_SECRET, SE_TOKEN)"
  recovery_window_in_days = 7
}
