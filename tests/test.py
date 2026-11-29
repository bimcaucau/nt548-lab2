
"""One test per requirement that can be checked on a deployed system.

Terraform:      MY_IP_CIDR=x.x.x.x/32 python3 -m pytest -v tests/test_requirements.py
CloudFormation: add DEPLOY=cloudformation (and STACK_NAME if not nt548-cfn)
"""
import json
import os
import subprocess

import pytest

DEPLOY = os.environ.get("DEPLOY", "terraform")
STACK = os.environ.get("STACK_NAME", "nt548-cfn")
REGION = os.environ.get("AWS_REGION", "us-east-1")
ANYWHERE = "0.0.0.0/0"


# ---------- helpers ----------
def run(args, timeout=60):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def run_json(args):
    result = run(args)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def aws(*args):
    return run_json(["aws", *args, "--region", REGION, "--output", "json"])


@pytest.fixture(scope="session")
def out():
    """IDs and IP addresses of what was deployed."""
    if DEPLOY == "terraform":
        data = run_json(["terraform", "-chdir=terraform", "output", "-json"])
        return {name: item["value"] for name, item in data.items()}
    assert DEPLOY == "cloudformation", "DEPLOY must be terraform or cloudformation"
    stack = aws("cloudformation", "describe-stacks", "--stack-name", STACK)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}


def subnet(subnet_id):
    return aws("ec2", "describe-subnets", "--subnet-ids", subnet_id)["Subnets"][0]


def security_group(group_id):
    return aws("ec2", "describe-security-groups", "--group-ids", group_id)["SecurityGroups"][0]


def default_route(subnet_id):
    """The 0.0.0.0/0 route of the table associated with a subnet."""
    tables = aws("ec2", "describe-route-tables", "--filters",
                 f"Name=association.subnet-id,Values={subnet_id}")["RouteTables"]
    assert len(tables) == 1, "subnet has no route table associated with it"
    routes = [r for r in tables[0]["Routes"] if r.get("DestinationCidrBlock") == ANYWHERE]
    assert len(routes) == 1, "no default route"
    assert routes[0]["State"] == "active"
    return routes[0]


def nat_gateway(out):
    return aws("ec2", "describe-nat-gateways", "--nat-gateway-ids",
               out["NatGatewayId"])["NatGateways"][0]


def instance(out, ip_filter, ip):
    data = aws("ec2", "describe-instances", "--filters",
               f"Name={ip_filter},Values={ip}",
               f"Name=vpc-id,Values={out['VpcId']}",
               "Name=instance-state-name,Values=running")
    found = [i for r in data["Reservations"] for i in r["Instances"]]
    assert len(found) == 1, "running instance not found"
    return found[0]


def public_instance(out):
    return instance(out, "ip-address", out["PublicInstanceIp"])


def private_instance(out):
    return instance(out, "private-ip-address", out["PrivateInstanceIp"])


def only_ssh_rule(group_id):
    """Assert there is exactly one inbound rule, for TCP 22, and return it."""
    rules = security_group(group_id)["IpPermissions"]
    assert len(rules) == 1, f"expected 1 inbound rule, got {rules}"
    rule = rules[0]
    assert (rule["IpProtocol"], rule.get("FromPort"), rule.get("ToPort")) == ("tcp", 22, 22)
    assert not rule.get("Ipv6Ranges") and not rule.get("PrefixListIds")
    return rule


def ssh(host, command, jump=None):
    args = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
            "-o", "StrictHostKeyChecking=accept-new"]
    if jump:
        args += ["-J", f"ec2-user@{jump}"]
    return run(args + [f"ec2-user@{host}", command])


@pytest.fixture(scope="session")
def public_ssh(out):
    """Connect to the public server once, so its identity is saved for jumps."""
    return ssh(out["PublicInstanceIp"], "exit 0")


def from_private(out, command):
    return ssh(out["PrivateInstanceIp"], command, jump=out["PublicInstanceIp"])


# ---------- VPC (3 points) ----------
def test_req01_vpc_is_available(out):
    vpc = aws("ec2", "describe-vpcs", "--vpc-ids", out["VpcId"])["Vpcs"][0]
    assert vpc["State"] == "available"


def test_req02_public_subnet_is_in_vpc(out):
    assert subnet(out["PublicSubnetId"])["VpcId"] == out["VpcId"]


def test_req03_private_subnet_is_in_vpc(out):
    assert out["PrivateSubnetId"] != out["PublicSubnetId"]
    assert subnet(out["PrivateSubnetId"])["VpcId"] == out["VpcId"]


def test_req04_internet_gateway_is_attached(out):
    igw = aws("ec2", "describe-internet-gateways", "--internet-gateway-ids",
              out["InternetGatewayId"])["InternetGateways"][0]
    assert out["VpcId"] in [a["VpcId"] for a in igw["Attachments"]]


def test_req05_default_security_group_exists_for_vpc(out):
    group = security_group(out["DefaultSecurityGroupId"])
    assert group["GroupName"] == "default"
    assert group["VpcId"] == out["VpcId"]


# ---------- Route tables (2 points) ----------
def test_req06_public_route_uses_internet_gateway(out):
    assert default_route(out["PublicSubnetId"]).get("GatewayId") == out["InternetGatewayId"]


def test_req07_private_route_uses_nat_gateway(out):
    assert default_route(out["PrivateSubnetId"]).get("NatGatewayId") == out["NatGatewayId"]


# ---------- NAT Gateway (1 point) ----------
def test_req08_nat_gateway_is_in_public_subnet(out):
    nat = nat_gateway(out)
    assert nat["State"] == "available"
    assert nat["SubnetId"] == out["PublicSubnetId"]


def test_req09_private_ec2_reaches_internet_through_nat(out, public_ssh):
    result = from_private(out, "curl -s --max-time 10 https://checkip.amazonaws.com")
    assert result.returncode == 0, result.stderr
    nat_ips = [a.get("PublicIp") for a in nat_gateway(out)["NatGatewayAddresses"]]
    assert result.stdout.strip() in nat_ips


# ---------- EC2 (2 points) ----------
def test_req10_public_ec2_is_in_public_subnet_with_public_ip(out):
    server = public_instance(out)
    assert server["SubnetId"] == out["PublicSubnetId"]
    assert server.get("PublicIpAddress") == out["PublicInstanceIp"]


def test_req11_private_ec2_is_in_private_subnet_without_public_ip(out):
    server = private_instance(out)
    assert server["SubnetId"] == out["PrivateSubnetId"]
    assert not server.get("PublicIpAddress")


def test_req12_public_ec2_accepts_ssh_from_internet(public_ssh):
    assert public_ssh.returncode == 0, public_ssh.stderr


def test_req13_private_ec2_accepts_ssh_through_public_ec2(out, public_ssh):
    result = from_private(out, "exit 0")
    assert result.returncode == 0, result.stderr


# ---------- Security groups (2 points) ----------
def test_req14_public_sg_allows_ssh_only_from_my_ip(out):
    my_ip = os.environ.get("MY_IP_CIDR")
    assert my_ip, "set MY_IP_CIDR first"
    rule = only_ssh_rule(out["PublicSecurityGroupId"])
    assert [r["CidrIp"] for r in rule["IpRanges"]] == [my_ip]
    assert not rule.get("UserIdGroupPairs")
    attached = [g["GroupId"] for g in public_instance(out)["SecurityGroups"]]
    assert attached == [out["PublicSecurityGroupId"]]


def test_req15_private_sg_allows_ssh_only_from_public_sg(out):
    rule = only_ssh_rule(out["PrivateSecurityGroupId"])
    assert [p["GroupId"] for p in rule["UserIdGroupPairs"]] == [out["PublicSecurityGroupId"]]
    assert not rule.get("IpRanges")
    attached = [g["GroupId"] for g in private_instance(out)["SecurityGroups"]]
    assert attached == [out["PrivateSecurityGroupId"]]


# ---------- Internet Gateway in use ----------
def test_req16_public_ec2_reaches_internet(out, public_ssh):
    result = ssh(out["PublicInstanceIp"],
                 "curl -sf --max-time 10 https://checkip.amazonaws.com")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == out["PublicInstanceIp"]

