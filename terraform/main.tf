module "vpc" {
  source              = "./modules/vpc"
  project             = var.project
  vpc_cidr            = var.vpc_cidr
  public_subnet_cidr  = var.public_subnet_cidr
  private_subnet_cidr = var.private_subnet_cidr
  availability_zone   = var.availability_zone
}

module "nat_gateway" {
  source           = "./modules/nat_gateway"
  project          = var.project
  public_subnet_id = module.vpc.public_subnet_id
  depends_on       = [module.vpc]
}

module "route_tables" {
  source              = "./modules/route_tables"
  project             = var.project
  vpc_id              = module.vpc.vpc_id
  internet_gateway_id = module.vpc.internet_gateway_id
  nat_gateway_id      = module.nat_gateway.nat_gateway_id
  public_subnet_id    = module.vpc.public_subnet_id
  private_subnet_id   = module.vpc.private_subnet_id
}

module "security_groups" {
  source     = "./modules/security_groups"
  project    = var.project
  vpc_id     = module.vpc.vpc_id
  my_ip_cidr = var.my_ip_cidr
}

module "ec2" {
  source                = "./modules/ec2"
  project               = var.project
  instance_type         = var.instance_type
  public_key            = file(pathexpand(var.public_key_path))
  public_subnet_id      = module.vpc.public_subnet_id
  private_subnet_id     = module.vpc.private_subnet_id
  public_sg_id          = module.security_groups.public_sg_id
  private_sg_id         = module.security_groups.private_sg_id
  instance_profile_name = var.instance_profile_name
  depends_on            = [module.route_tables]
}
