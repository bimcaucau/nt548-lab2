variable "project" { type = string }
variable "vpc_id" { type = string }
variable "my_ip_cidr" { type = string }

resource "aws_security_group" "public" {
  #checkov:skip=CKV_AWS_382:Unrestricted outbound access is required for NAT and internet connectivity in Lab 1.
  #checkov:skip=CKV2_AWS_5:False positive. The group is attached to the public EC2 in the ec2 module (passed as public_sg_id); Checkov cannot follow module outputs.
  name        = "${var.project}-public-sg"
  description = "Public EC2: SSH from one IP only"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.project}-public-sg" }
}

resource "aws_security_group" "private" {
  #checkov:skip=CKV_AWS_382:Unrestricted outbound access is required for NAT and internet connectivity in Lab 1.
  #checkov:skip=CKV2_AWS_5:False positive. The group is attached to the private EC2 in the ec2 module (passed as private_sg_id); Checkov cannot follow module outputs.
  name        = "${var.project}-private-sg"
  description = "Private EC2: SSH from public EC2 only"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.project}-private-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "public_ssh" {
  description       = "Allow SSH from the authorized IP only"
  security_group_id = aws_security_group.public.id
  cidr_ipv4         = var.my_ip_cidr
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
}

resource "aws_vpc_security_group_ingress_rule" "private_ssh" {
  #checkov:skip=CKV_AWS_24:False positive. Source is referenced_security_group_id (the public SG), not 0.0.0.0/0. Checkov only recognises security_groups/source_security_group_id, so a rule without a CIDR is wrongly treated as open to the Internet.
  description                  = "Allow SSH from the public EC2 security group only"
  security_group_id            = aws_security_group.private.id
  referenced_security_group_id = aws_security_group.public.id
  ip_protocol                  = "tcp"
  from_port                    = 22
  to_port                      = 22
}

resource "aws_vpc_security_group_egress_rule" "public_all" {
  description       = "Allow all outbound traffic (internet through the Internet Gateway)"
  security_group_id = aws_security_group.public.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_vpc_security_group_egress_rule" "private_all" {
  description       = "Allow all outbound traffic (internet through the NAT Gateway)"
  security_group_id = aws_security_group.private.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

output "public_sg_id" { value = aws_security_group.public.id }
output "private_sg_id" { value = aws_security_group.private.id }
