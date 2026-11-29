variable "project" { type = string }
variable "public_subnet_id" { type = string }

resource "aws_eip" "nat" {
  #checkov:skip=CKV2_AWS_19:False positive. This Elastic IP belongs to the NAT Gateway (allocation_id below), not to an EC2 instance, so it is in use.
  domain = "vpc"
  tags   = { Name = "${var.project}-nat-eip" }
}

resource "aws_nat_gateway" "this" {
  allocation_id = aws_eip.nat.id
  subnet_id     = var.public_subnet_id # NAT lives in the PUBLIC subnet
  tags          = { Name = "${var.project}-nat" }
}

output "nat_gateway_id" { value = aws_nat_gateway.this.id }
