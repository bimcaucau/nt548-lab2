# NT548 - Bài thực hành 01

Dùng Terraform và CloudFormation để quản lý và triển khai hạ tầng AWS

Gồm: VPC, Public/Private Subnet, Internet Gateway, Default Security Group, NAT Gateway, Route Table, Security Group và 2 EC2 (public, private).

## Cấu trúc thư mục

- `terraform/`: code Terraform (các module nằm trong `terraform/modules/`)
- `cloudformation/`: template CloudFormation (các module nằm trong `cloudformation/modules/`)
- `tests/`: test case viết bằng pytest

## Yêu cầu

- AWS CLI v2
- Terraform từ 1.11 trở lên
- OpenSSH, Python 3, pytest, curl
- Linux hoặc WSL

## Chuẩn bị

```bash
ssh-keygen -t ed25519 -f ~/.ssh/nt548-key
```

```bash
export AWS_REGION=ap-southeast-2
export MY_IP_CIDR="$(curl -s https://checkip.amazonaws.com)/32"
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/nt548-key
```

## Terraform

### 1. Tạo S3 bucket lưu state (chỉ làm một lần)

```bash
aws s3 mb s3://TEN-BUCKET --region ap-southeast-2
aws s3api put-bucket-versioning --bucket TEN-BUCKET --versioning-configuration Status=Enabled
```

### 2. Tạo file cấu hình

```bash
cp terraform/backend.hcl.example terraform/backend.hcl
cp terraform/terraform.tfvars.example terraform/terraform.tfvars
```

Trong `backend.hcl`, điền tên bucket:

```hcl
bucket = "TEN-BUCKET"
```

Trong `terraform.tfvars`, điền:

```hcl
region            = "ap-southeast-2"
availability_zone = "ap-southeast-2a"
my_ip_cidr        = "IP-CUA-BAN/32"
public_key_path   = "~/.ssh/nt548-key.pub"
```

### 3. Deploy

```bash
terraform -chdir=terraform init -backend-config=backend.hcl
terraform -chdir=terraform validate
terraform -chdir=terraform plan -out tfplan
terraform -chdir=terraform apply tfplan
terraform -chdir=terraform output
```

## CloudFormation

Import key chỉ cần làm một lần trong mỗi region:

```bash
aws ec2 import-key-pair --key-name nt548-key --public-key-material fileb://~/.ssh/nt548-key.pub
```

Tạo bucket chứa template (dùng bucket khác với bucket lưu Terraform state):

```bash
export CFN_BUCKET=TEN-BUCKET-CHO-CLOUDFORMATION
aws s3 mb s3://$CFN_BUCKET
```

Deploy:

```bash
cd cloudformation
aws cloudformation package --template-file main.yaml --s3-bucket $CFN_BUCKET --output-template-file packaged.yaml
aws cloudformation deploy --template-file packaged.yaml --stack-name nt548-cfn \
  --parameter-overrides MyIpCidr=$MY_IP_CIDR KeyName=nt548-key AvailabilityZone=ap-southeast-2a
cd ..
```

Xem kết quả:

```bash
aws cloudformation describe-stacks --stack-name nt548-cfn --query "Stacks[0].Outputs" --output table
```

## Kết nối SSH

Thay `<PUBLIC_IP>` và `<PRIVATE_IP>` bằng giá trị trong output.

```bash
# Vào Public EC2
ssh ec2-user@<PUBLIC_IP>

# Vào Private EC2 thông qua Public EC2
ssh -J ec2-user@<PUBLIC_IP> ec2-user@<PRIVATE_IP>
```

## Chạy test

```bash
# Terraform
DEPLOY=terraform python3 -m pytest -v tests/test.py

# CloudFormation
DEPLOY=cloudformation STACK_NAME=nt548-cfn python3 -m pytest -v tests/test.py
```
