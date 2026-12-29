terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.6"
    }
  }
}

provider "docker" {}

resource "docker_volume" "observability" {
  for_each = toset(["prometheus", "grafana", "loki", "tempo"])
  name     = "opspilot_${each.key}"
}
