"""Deployment entry points of the Docker Compose stack (`compose.yaml`).

Every service of the stack starts through one of these modules, so the
variables a deployment reads are read here and nowhere else in the stack
(`tests/test_compose_file.py` checks that against `.env.example`).
"""
