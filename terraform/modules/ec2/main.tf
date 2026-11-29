variable "project" { type = string }
variable "instance_type" { type = string }
variable "public_key" { type = string }
variable "public_subnet_id" { type = string }
variable "private_subnet_id" { type = string }
variable "public_sg_id" { type = string }
variable "private_sg_id" { type = string }
variable "instance_profile_name" { type = string }

# Latest Amazon Linux 2023 AMI for the current region
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_key_pair" "this" {
  key_name   = "${var.project}-key"
  public_key = var.public_key
}

resource "aws_instance" "public" {
  #checkov:skip=CKV_AWS_88:This is the bastion host of Lab 1. It must have a public IP so we can SSH into it from the Internet. Access is limited to one IP by the security group.
  ami                         = data.aws_ssm_parameter.al2023.value
  instance_type               = var.instance_type
  subnet_id                   = var.public_subnet_id
  vpc_security_group_ids      = [var.public_sg_id]
  associate_public_ip_address = true
  key_name                    = aws_key_pair.this.key_name
  iam_instance_profile        = var.instance_profile_name
  tags                        = { Name = "${var.project}-public-ec2" }

  metadata_options {
    http_tokens = "required"
  }

  root_block_device {
    encrypted = true
  }

  monitoring    = true
  ebs_optimized = true
}

resource "aws_instance" "private" {
  ami                         = data.aws_ssm_parameter.al2023.value
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  vpc_security_group_ids      = [var.private_sg_id]
  associate_public_ip_address = false
  key_name                    = aws_key_pair.this.key_name
  iam_instance_profile        = var.instance_profile_name
  tags                        = { Name = "${var.project}-private-ec2" }

  metadata_options {
    http_tokens = "required"
  }

  root_block_device {
    encrypted = true
  }

  monitoring    = true
  ebs_optimized = true
}

output "public_ip" { value = aws_instance.public.public_ip }
output "private_ip" { value = aws_instance.private.private_ip }
