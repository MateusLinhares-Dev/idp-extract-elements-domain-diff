resource "aws_security_group" "lambda" {
  name        = "${local.name}-lambda"
  description = "Lambdas do EDGE IDP"
  vpc_id      = var.vpc_id

  egress {
    description = "SE Suite, Bedrock, SNS, Secrets Manager (via NAT) e Redis"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "redis" {
  name        = "${local.name}-redis"
  description = "Redis do EDGE IDP: só as Lambdas"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Redis a partir das Lambdas"
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.lambda.id]
  }
}

resource "aws_elasticache_subnet_group" "redis" {
  name       = "${local.name}-redis"
  subnet_ids = var.private_subnet_ids
}

resource "aws_elasticache_replication_group" "jobs" {
  replication_group_id       = "${local.name}-jobs"
  description                = "Estado dos jobs, idempotencia e locks do EDGE IDP"
  engine                     = "redis"
  engine_version             = "7.1"
  node_type                  = var.redis_node_type
  num_cache_clusters         = 1
  port                       = 6379
  parameter_group_name       = "default.redis7"
  subnet_group_name          = aws_elasticache_subnet_group.redis.name
  security_group_ids         = [aws_security_group.redis.id]
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  snapshot_retention_limit   = 1
  apply_immediately          = true
}
