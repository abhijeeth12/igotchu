"""Project discovery: what is actually in this repository?

Produces structured facts with evidence. Every signal records its strength:
  strong - observed in code usage, configuration, or a defining file
  weak   - only a declared dependency, an env-var name, or a naming hint
Absence of a signal is recorded together with what was searched, so later
N/A decisions can cite the investigation instead of "file not visible".
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .util import (LANG_BY_EXT, Repo, evidence, find_all, is_agent_meta_path, is_containerfile_path,
                   is_fixture_path, is_test_path, now_iso, TOOL_VERSION)

# name -> (category, label, python_module_or_None)
TECH: Dict[str, Tuple[str, str, Optional[str]]] = {
    # backend frameworks
    "express": ("backend_framework", "Express", None), "fastify": ("backend_framework", "Fastify", None),
    "koa": ("backend_framework", "Koa", None), "hono": ("backend_framework", "Hono", None),
    "@nestjs/core": ("backend_framework", "NestJS", None), "@hapi/hapi": ("backend_framework", "hapi", None),
    "fastapi": ("backend_framework", "FastAPI", "fastapi"), "flask": ("backend_framework", "Flask", "flask"),
    "django": ("backend_framework", "Django", "django"), "starlette": ("backend_framework", "Starlette", "starlette"),
    "aiohttp": ("backend_framework", "aiohttp", "aiohttp"), "litestar": ("backend_framework", "Litestar", "litestar"),
    "rails": ("backend_framework", "Rails", None), "sinatra": ("backend_framework", "Sinatra", None),
    "github.com/gin-gonic/gin": ("backend_framework", "Gin", None), "github.com/labstack/echo/v4": ("backend_framework", "Echo", None),
    "github.com/gofiber/fiber/v2": ("backend_framework", "Fiber", None), "github.com/go-chi/chi/v5": ("backend_framework", "chi", None),
    "actix-web": ("backend_framework", "Actix Web", None), "axum": ("backend_framework", "Axum", None),
    "spring-boot-starter-web": ("backend_framework", "Spring Boot", None), "laravel/framework": ("backend_framework", "Laravel", None),
    # frontend / full-stack frameworks
    "react": ("frontend_framework", "React", None), "react-dom": ("frontend_framework", "React DOM", None),
    "vue": ("frontend_framework", "Vue", None), "svelte": ("frontend_framework", "Svelte", None),
    "@angular/core": ("frontend_framework", "Angular", None), "solid-js": ("frontend_framework", "Solid", None),
    "preact": ("frontend_framework", "Preact", None),
    "next": ("fullstack_framework", "Next.js", None), "nuxt": ("fullstack_framework", "Nuxt", None),
    "@remix-run/react": ("fullstack_framework", "Remix", None), "@sveltejs/kit": ("fullstack_framework", "SvelteKit", None),
    "astro": ("fullstack_framework", "Astro", None), "gatsby": ("ssg", "Gatsby", None),
    "@tanstack/react-start": ("fullstack_framework", "TanStack Start", None), "react-router": ("frontend_router", "React Router", None),
    "vite": ("build_tool", "Vite", None), "webpack": ("build_tool", "webpack", None),
    "@docusaurus/core": ("ssg", "Docusaurus", None), "vitepress": ("ssg", "VitePress", None),
    "@11ty/eleventy": ("ssg", "Eleventy", None), "mkdocs": ("ssg", "MkDocs", "mkdocs"),
    # CMS
    "@sanity/client": ("cms", "Sanity", None), "contentful": ("cms", "Contentful", None),
    "@strapi/strapi": ("cms", "Strapi", None), "payload": ("cms", "Payload CMS", None),
    "wagtail": ("cms", "Wagtail", "wagtail"), "@payloadcms/next": ("cms", "Payload CMS", None),
    # databases / ORMs
    "pg": ("database_driver", "node-postgres", None), "postgres": ("database_driver", "postgres.js", None),
    "mysql2": ("database_driver", "mysql2", None), "mysql": ("database_driver", "mysql", None),
    "mongodb": ("database_driver", "MongoDB driver", None), "mongoose": ("orm", "Mongoose", None),
    "better-sqlite3": ("database_driver", "better-sqlite3", None), "sqlite3": ("database_driver", "sqlite3", None),
    "@prisma/client": ("orm", "Prisma", None), "prisma": ("orm_tooling", "Prisma CLI", None),
    "drizzle-orm": ("orm", "Drizzle", None), "typeorm": ("orm", "TypeORM", None),
    "sequelize": ("orm", "Sequelize", None), "knex": ("query_builder", "Knex", None),
    "kysely": ("query_builder", "Kysely", None), "@mikro-orm/core": ("orm", "MikroORM", None),
    "@supabase/supabase-js": ("database_driver", "Supabase", None), "firebase": ("baas", "Firebase", None),
    "firebase-admin": ("baas", "Firebase Admin", None), "@planetscale/database": ("database_driver", "PlanetScale", None),
    "@neondatabase/serverless": ("database_driver", "Neon", None),
    "psycopg2": ("database_driver", "psycopg2", "psycopg2"), "psycopg2-binary": ("database_driver", "psycopg2", "psycopg2"),
    "psycopg": ("database_driver", "psycopg 3", "psycopg"), "asyncpg": ("database_driver", "asyncpg", "asyncpg"),
    "pymysql": ("database_driver", "PyMySQL", "pymysql"), "pymongo": ("database_driver", "PyMongo", "pymongo"),
    "motor": ("database_driver", "Motor", "motor"), "sqlalchemy": ("orm", "SQLAlchemy", "sqlalchemy"),
    "sqlmodel": ("orm", "SQLModel", "sqlmodel"), "tortoise-orm": ("orm", "Tortoise ORM", "tortoise"),
    "peewee": ("orm", "Peewee", "peewee"), "alembic": ("migrations_tool", "Alembic", "alembic"),
    "django-ninja": ("backend_framework", "Django Ninja", "ninja"), "djangorestframework": ("backend_framework", "Django REST Framework", "rest_framework"),
    "gorm.io/gorm": ("orm", "GORM", None), "github.com/jackc/pgx/v5": ("database_driver", "pgx", None),
    "diesel": ("orm", "Diesel", None), "sqlx": ("database_driver", "SQLx", None),
    # cache
    "redis": ("cache", "Redis client", "redis"), "ioredis": ("cache", "ioredis", None),
    "@upstash/redis": ("cache", "Upstash Redis", None), "memcached": ("cache", "memcached", None),
    "node-cache": ("cache", "node-cache", None), "lru-cache": ("cache", "lru-cache", None),
    # queues / jobs
    "bull": ("queue", "Bull", None), "bullmq": ("queue", "BullMQ", None), "bee-queue": ("queue", "Bee-Queue", None),
    "agenda": ("queue", "Agenda", None), "pg-boss": ("queue", "pg-boss", None), "graphile-worker": ("queue", "Graphile Worker", None),
    "@aws-sdk/client-sqs": ("queue", "AWS SQS", None), "kafkajs": ("queue", "KafkaJS", None),
    "amqplib": ("queue", "RabbitMQ (amqplib)", None), "inngest": ("queue", "Inngest", None),
    "@trigger.dev/sdk": ("queue", "Trigger.dev", None), "node-cron": ("scheduler", "node-cron", None),
    "celery": ("queue", "Celery", "celery"), "rq": ("queue", "RQ", "rq"), "dramatiq": ("queue", "Dramatiq", "dramatiq"),
    "arq": ("queue", "arq", "arq"), "apscheduler": ("scheduler", "APScheduler", "apscheduler"),
    "kafka-python": ("queue", "kafka-python", "kafka"), "confluent-kafka": ("queue", "confluent-kafka", "confluent_kafka"),
    "pika": ("queue", "RabbitMQ (pika)", "pika"), "sidekiq": ("queue", "Sidekiq", None),
    # auth
    "passport": ("auth", "Passport", None), "jsonwebtoken": ("auth_jwt", "jsonwebtoken", None),
    "jose": ("auth_jwt", "jose", None), "next-auth": ("auth", "NextAuth/Auth.js", None),
    "@auth/core": ("auth", "Auth.js", None), "@clerk/nextjs": ("auth", "Clerk", None),
    "@clerk/clerk-sdk-node": ("auth", "Clerk", None), "lucia": ("auth", "Lucia", None),
    "better-auth": ("auth", "Better Auth", None), "express-session": ("session", "express-session", None),
    "cookie-session": ("session", "cookie-session", None), "iron-session": ("session", "iron-session", None),
    "@supabase/auth-helpers-nextjs": ("auth", "Supabase Auth", None), "@supabase/ssr": ("auth", "Supabase SSR auth", None),
    "bcrypt": ("password_hashing", "bcrypt", "bcrypt"), "bcryptjs": ("password_hashing", "bcryptjs", None),
    "argon2": ("password_hashing", "argon2", None), "argon2-cffi": ("password_hashing", "argon2-cffi", "argon2"),
    "passlib": ("password_hashing", "passlib", "passlib"), "pyjwt": ("auth_jwt", "PyJWT", "jwt"),
    "python-jose": ("auth_jwt", "python-jose", "jose"), "authlib": ("auth", "Authlib", "authlib"),
    "django-allauth": ("auth", "django-allauth", "allauth"), "flask-login": ("auth", "Flask-Login", "flask_login"),
    "fastapi-users": ("auth", "FastAPI Users", "fastapi_users"), "devise": ("auth", "Devise", None),
    # payments
    "stripe": ("payments", "Stripe", "stripe"), "@stripe/stripe-js": ("payments_client", "Stripe.js", None),
    "razorpay": ("payments", "Razorpay", "razorpay"), "@paypal/checkout-server-sdk": ("payments", "PayPal", None),
    "@paypal/paypal-server-sdk": ("payments", "PayPal", None), "paypalrestsdk": ("payments", "PayPal", "paypalrestsdk"),
    "braintree": ("payments", "Braintree", "braintree"), "@adyen/api-library": ("payments", "Adyen", None),
    "adyen": ("payments", "Adyen", "Adyen"), "square": ("payments", "Square", None),
    "@lemonsqueezy/lemonsqueezy.js": ("payments", "Lemon Squeezy", None), "@paddle/paddle-node-sdk": ("payments", "Paddle", None),
    "mollie-api-python": ("payments", "Mollie", "mollie"), "@mollie/api-client": ("payments", "Mollie", None),
    # webhooks (verification libs)
    "svix": ("webhook_verification", "Svix", "svix"),
    # uploads / storage
    "multer": ("upload", "multer", None), "formidable": ("upload", "formidable", None),
    "busboy": ("upload", "busboy", None), "@aws-sdk/client-s3": ("object_storage", "AWS S3", None),
    "boto3": ("cloud_sdk", "boto3", "boto3"), "python-multipart": ("upload", "python-multipart", "multipart"),
    "@vercel/blob": ("object_storage", "Vercel Blob", None), "uploadthing": ("upload", "UploadThing", None),
    # AI / LLM
    "openai": ("llm", "OpenAI SDK", "openai"), "@anthropic-ai/sdk": ("llm", "Anthropic SDK", None),
    "anthropic": ("llm", "Anthropic SDK", "anthropic"), "@google/genai": ("llm", "Google GenAI", None),
    "google-genai": ("llm", "Google GenAI", "google.genai"), "google-generativeai": ("llm", "Google Generative AI", "google.generativeai"),
    "ai": ("llm", "Vercel AI SDK", None), "@ai-sdk/openai": ("llm", "AI SDK OpenAI", None),
    "@ai-sdk/anthropic": ("llm", "AI SDK Anthropic", None), "langchain": ("llm_framework", "LangChain", "langchain"),
    "@langchain/core": ("llm_framework", "LangChain.js", None), "langchain-core": ("llm_framework", "LangChain", "langchain_core"),
    "langgraph": ("llm_framework", "LangGraph", "langgraph"), "@langchain/langgraph": ("llm_framework", "LangGraph.js", None),
    "llama-index": ("llm_framework", "LlamaIndex", "llama_index"), "llamaindex": ("llm_framework", "LlamaIndex.TS", None),
    "litellm": ("llm", "LiteLLM", "litellm"), "ollama": ("llm", "Ollama", "ollama"), "cohere": ("llm", "Cohere", "cohere"),
    "mistralai": ("llm", "Mistral", "mistralai"), "groq": ("llm", "Groq", "groq"), "dspy": ("llm_framework", "DSPy", "dspy"),
    "@modelcontextprotocol/sdk": ("llm_tools", "MCP SDK", None), "mcp": ("llm_tools", "MCP SDK", "mcp"),
    "pinecone": ("vector_db", "Pinecone", "pinecone"), "@pinecone-database/pinecone": ("vector_db", "Pinecone", None),
    "chromadb": ("vector_db", "Chroma", "chromadb"), "weaviate-client": ("vector_db", "Weaviate", "weaviate"),
    "qdrant-client": ("vector_db", "Qdrant", "qdrant_client"), "@qdrant/js-client-rest": ("vector_db", "Qdrant", None),
    "pgvector": ("vector_db", "pgvector", "pgvector"), "faiss-cpu": ("vector_db", "FAISS", "faiss"),
    "lancedb": ("vector_db", "LanceDB", "lancedb"),
    "promptfoo": ("llm_eval", "promptfoo", None), "ragas": ("llm_eval", "Ragas", "ragas"),
    "deepeval": ("llm_eval", "DeepEval", "deepeval"), "braintrust": ("llm_eval", "Braintrust", "braintrust"),
    "langsmith": ("llm_eval", "LangSmith", "langsmith"), "inspect-ai": ("llm_eval", "Inspect", "inspect_ai"),
    # ML
    "torch": ("ml", "PyTorch", "torch"), "tensorflow": ("ml", "TensorFlow", "tensorflow"),
    "scikit-learn": ("ml", "scikit-learn", "sklearn"), "xgboost": ("ml", "XGBoost", "xgboost"),
    "lightgbm": ("ml", "LightGBM", "lightgbm"), "transformers": ("ml", "Transformers", "transformers"),
    "jax": ("ml", "JAX", "jax"), "keras": ("ml", "Keras", "keras"), "mlflow": ("ml_ops", "MLflow", "mlflow"),
    "wandb": ("ml_ops", "Weights & Biases", "wandb"), "dvc": ("ml_ops", "DVC", "dvc"),
    # data engineering
    "apache-airflow": ("data_pipeline", "Airflow", "airflow"), "dagster": ("data_pipeline", "Dagster", "dagster"),
    "prefect": ("data_pipeline", "Prefect", "prefect"), "dbt-core": ("data_pipeline", "dbt", "dbt"),
    "pyspark": ("data_pipeline", "Spark", "pyspark"), "great-expectations": ("data_quality", "Great Expectations", "great_expectations"),
    "pandera": ("data_quality", "Pandera", "pandera"), "pandas": ("dataframe", "pandas", "pandas"),
    "polars": ("dataframe", "Polars", "polars"), "duckdb": ("database_driver", "DuckDB", "duckdb"),
    "soda-core": ("data_quality", "Soda", "soda"),
    # mobile
    "react-native": ("mobile", "React Native", None), "expo": ("mobile", "Expo", None),
    "@react-native-async-storage/async-storage": ("mobile_storage", "AsyncStorage", None),
    "expo-secure-store": ("mobile_secure_storage", "Expo SecureStore", None),
    "react-native-keychain": ("mobile_secure_storage", "react-native-keychain", None),
    "flutter": ("mobile", "Flutter", None), "flutter_secure_storage": ("mobile_secure_storage", "flutter_secure_storage", None),
    "shared_preferences": ("mobile_storage", "shared_preferences", None), "@capacitor/core": ("mobile", "Capacitor", None),
    # testing
    "jest": ("testing", "Jest", None), "vitest": ("testing", "Vitest", None), "mocha": ("testing", "Mocha", None),
    "ava": ("testing", "AVA", None), "@playwright/test": ("e2e", "Playwright", None), "cypress": ("e2e", "Cypress", None),
    "@testing-library/react": ("testing_ui", "Testing Library", None), "supertest": ("testing_api", "supertest", None),
    "pytest": ("testing", "pytest", "pytest"), "hypothesis": ("testing_property", "Hypothesis", "hypothesis"),
    "fast-check": ("testing_property", "fast-check", None), "playwright": ("e2e", "Playwright (Python)", "playwright"),
    "selenium": ("e2e", "Selenium", "selenium"), "k6": ("load_testing", "k6", None), "locust": ("load_testing", "Locust", "locust"),
    "@axe-core/playwright": ("a11y_testing", "axe-core", None), "jest-axe": ("a11y_testing", "jest-axe", None),
    "stryker-cli": ("mutation_testing", "Stryker", None), "@stryker-mutator/core": ("mutation_testing", "Stryker", None),
    "mutmut": ("mutation_testing", "mutmut", "mutmut"), "msw": ("testing_mock", "MSW", None),
    "testcontainers": ("testing_integration", "Testcontainers", "testcontainers"),
    # HTTP clients
    "axios": ("http_client", "axios", None), "node-fetch": ("http_client", "node-fetch", None),
    "got": ("http_client", "got", None), "ky": ("http_client", "ky", None), "undici": ("http_client", "undici", None),
    "superagent": ("http_client", "superagent", None), "requests": ("http_client", "requests", "requests"),
    "httpx": ("http_client", "httpx", "httpx"), "urllib3": ("http_client", "urllib3", "urllib3"),
    # validation
    "zod": ("validation", "Zod", None), "joi": ("validation", "Joi", None), "yup": ("validation", "Yup", None),
    "valibot": ("validation", "Valibot", None), "class-validator": ("validation", "class-validator", None),
    "ajv": ("validation", "Ajv", None), "express-validator": ("validation", "express-validator", None),
    "@sinclair/typebox": ("validation", "TypeBox", None), "pydantic": ("validation", "Pydantic", "pydantic"),
    "marshmallow": ("validation", "marshmallow", "marshmallow"), "cerberus": ("validation", "Cerberus", "cerberus"),
    # config validation
    "envalid": ("env_validation", "envalid", None), "@t3-oss/env-nextjs": ("env_validation", "t3-env", None),
    "@t3-oss/env-core": ("env_validation", "t3-env", None), "pydantic-settings": ("env_validation", "pydantic-settings", "pydantic_settings"),
    "dotenv": ("env_loading", "dotenv", None), "python-dotenv": ("env_loading", "python-dotenv", "dotenv"),
    # logging / observability
    "pino": ("logging", "pino", None), "winston": ("logging", "winston", None), "bunyan": ("logging", "bunyan", None),
    "loguru": ("logging", "loguru", "loguru"), "structlog": ("logging", "structlog", "structlog"),
    "@sentry/node": ("error_tracking", "Sentry", None), "@sentry/nextjs": ("error_tracking", "Sentry", None),
    "@sentry/react": ("error_tracking", "Sentry", None), "@sentry/react-native": ("error_tracking", "Sentry", None),
    "sentry-sdk": ("error_tracking", "Sentry", "sentry_sdk"), "@bugsnag/js": ("error_tracking", "Bugsnag", None),
    "rollbar": ("error_tracking", "Rollbar", "rollbar"), "@opentelemetry/api": ("observability", "OpenTelemetry", None),
    "@opentelemetry/sdk-node": ("observability", "OpenTelemetry", None), "opentelemetry-api": ("observability", "OpenTelemetry", "opentelemetry"),
    "opentelemetry-sdk": ("observability", "OpenTelemetry", "opentelemetry"), "dd-trace": ("observability", "Datadog APM", None),
    "ddtrace": ("observability", "Datadog APM", "ddtrace"), "prom-client": ("metrics", "prom-client", None),
    "prometheus-client": ("metrics", "prometheus_client", "prometheus_client"), "newrelic": ("observability", "New Relic", "newrelic"),
    "@vercel/otel": ("observability", "Vercel OTel", None), "posthog-node": ("analytics", "PostHog", None),
    # security middleware
    "helmet": ("security_headers", "helmet", None), "@fastify/helmet": ("security_headers", "fastify-helmet", None),
    "cors": ("cors", "cors", None), "@fastify/cors": ("cors", "fastify-cors", None),
    "csurf": ("csrf", "csurf", None), "csrf-csrf": ("csrf", "csrf-csrf", None), "flask-wtf": ("csrf", "Flask-WTF", "flask_wtf"),
    "express-rate-limit": ("rate_limit", "express-rate-limit", None), "rate-limiter-flexible": ("rate_limit", "rate-limiter-flexible", None),
    "@upstash/ratelimit": ("rate_limit", "Upstash Ratelimit", None), "slowapi": ("rate_limit", "SlowAPI", "slowapi"),
    "django-ratelimit": ("rate_limit", "django-ratelimit", "django_ratelimit"), "flask-limiter": ("rate_limit", "Flask-Limiter", "flask_limiter"),
    "@fastify/rate-limit": ("rate_limit", "fastify-rate-limit", None), "dompurify": ("sanitizer", "DOMPurify", None),
    "isomorphic-dompurify": ("sanitizer", "DOMPurify", None), "sanitize-html": ("sanitizer", "sanitize-html", None),
    "bleach": ("sanitizer", "bleach", "bleach"), "nh3": ("sanitizer", "nh3", "nh3"),
    # state management
    "redux": ("state_mgmt", "Redux", None), "@reduxjs/toolkit": ("state_mgmt", "Redux Toolkit", None),
    "zustand": ("state_mgmt", "Zustand", None), "mobx": ("state_mgmt", "MobX", None), "jotai": ("state_mgmt", "Jotai", None),
    "recoil": ("state_mgmt", "Recoil", None), "pinia": ("state_mgmt", "Pinia", None),
    "@tanstack/react-query": ("server_state", "TanStack Query", None), "swr": ("server_state", "SWR", None),
    "@apollo/client": ("server_state", "Apollo Client", None),
    # API contracts
    "@trpc/server": ("api_contract", "tRPC", None), "graphql": ("api_contract", "GraphQL", "graphql"),
    "@apollo/server": ("backend_framework", "Apollo Server", None), "openapi-typescript": ("api_contract", "openapi-typescript", None),
    "@hey-api/openapi-ts": ("api_contract", "openapi-ts", None), "strawberry-graphql": ("api_contract", "Strawberry", "strawberry"),
    # lint / types
    "eslint": ("lint", "ESLint", None), "@biomejs/biome": ("lint", "Biome", None), "prettier": ("format", "Prettier", None),
    "typescript": ("types", "TypeScript", None), "ruff": ("lint", "Ruff", "ruff"), "flake8": ("lint", "flake8", "flake8"),
    "pylint": ("lint", "pylint", "pylint"), "black": ("format", "Black", "black"), "mypy": ("types", "mypy", "mypy"),
    "pyright": ("types", "Pyright", None), "oxlint": ("lint", "oxlint", None),
    # i18n / SEO helpers
    "next-sitemap": ("seo", "next-sitemap", None), "next-seo": ("seo", "next-seo", None), "next-intl": ("i18n", "next-intl", None),
    "i18next": ("i18n", "i18next", None), "react-i18next": ("i18n", "react-i18next", None),
}

CATEGORY_SIGNALS = {
    "backend_framework": ["http_server"], "fullstack_framework": ["frontend_web", "http_server"],
    "frontend_framework": ["frontend_web"], "ssg": ["frontend_web", "content_site"], "cms": ["content_site"],
    "database_driver": ["database"], "orm": ["database"], "query_builder": ["database"], "baas": ["database", "auth"],
    "migrations_tool": ["database", "migrations"], "cache": ["cache"], "queue": ["background_jobs"],
    "scheduler": ["background_jobs"], "auth": ["auth"], "auth_jwt": ["auth", "jwt"], "session": ["auth", "cookies_session"],
    "password_hashing": ["auth", "password_auth"], "payments": ["payments"], "upload": ["file_upload"],
    "object_storage": ["file_upload"], "llm": ["llm"], "llm_framework": ["llm"], "vector_db": ["rag", "llm"],
    "llm_tools": ["llm", "llm_tools"], "ml": ["ml"], "data_pipeline": ["data_pipeline"], "mobile": ["mobile"],
    "testing": ["has_tests"], "e2e": ["has_tests", "e2e_tests"],
}

# What we search for each signal, used verbatim as evidence for "not found" (N/A) decisions.
SIGNAL_INDICATORS = {
    "http_server": "backend framework dependencies, server construction calls (express(), FastAPI(), Flask(), createServer, ListenAndServe, gin.Default), route files (app/**/route.*, pages/api/**)",
    "frontend_web": "frontend/full-stack framework dependencies, index.html entry points, .jsx/.tsx/.vue/.svelte/.astro files",
    "database": "database drivers/ORMs, schema files (schema.prisma, *.sql), migration directories, DATABASE_URL-style env names, compose services (postgres/mysql/mongo/redis)",
    "migrations": "prisma/migrations, migrations/, alembic/versions, db/migrate, supabase/migrations, drizzle/, Flyway V*__*.sql, Django migrations",
    "auth": "auth libraries, JWT/session usage, login routes, auth middleware/decorators, password hashing",
    "payments": "payment SDK dependencies (stripe, razorpay, paypal, braintree, adyen, square, paddle, mollie, lemonsqueezy), provider API hosts in source, provider env-var names",
    "webhooks": "routes or handlers whose path/name contains 'webhook', provider signature headers (stripe-signature, x-hub-signature, svix-*)",
    "background_jobs": "queue/scheduler dependencies (bull, bullmq, celery, rq, sidekiq, kafka, sqs, rabbitmq, inngest, cron libs), worker entry points",
    "cache": "cache client dependencies (redis, ioredis, memcached, lru-cache), cache decorators",
    "file_upload": "upload middleware (multer, formidable, busboy, python-multipart, UploadFile), object storage SDKs, presigned URL calls",
    "llm": "LLM SDKs/frameworks (openai, anthropic, google-genai, langchain, llamaindex, litellm, ai sdk), provider API hosts, provider env-var names",
    "rag": "vector database clients (pinecone, chroma, qdrant, weaviate, pgvector, faiss), embeddings calls",
    "llm_tools": "tool/function-calling usage (tools=, tool_choice, bind_tools, @tool, MCP SDK)",
    "ml": "ML training libraries (torch, tensorflow, scikit-learn, xgboost, transformers), training scripts, notebooks",
    "mobile": "react-native/expo/flutter/capacitor dependencies, AndroidManifest.xml, *.xcodeproj, Info.plist, pubspec.yaml",
    "docker": "Dockerfile/Containerfile, docker-compose files",
    "kubernetes": "YAML manifests with apiVersion+kind (Deployment, StatefulSet, Pod, Job, CronJob, DaemonSet), Helm charts, kustomization.yaml",
    "terraform": "*.tf files, Terraform lock files",
    "github_actions": ".github/workflows/*.yml",
    "ci": "GitHub Actions, GitLab CI, CircleCI, Jenkinsfile, Azure Pipelines, Bitbucket Pipelines, Buildkite configs",
    "data_pipeline": "Airflow/Dagster/Prefect/dbt/Spark dependencies, dags/ folders, dbt_project.yml",
    "content_site": "static site generators, CMS SDKs, content directories (content/, posts/, *.mdx)",
    "noindex_app": "global X-Robots-Tag: noindex headers, root robots noindex metadata, or Disallow: / without public sitemap/content",
    "multitenant": "tenant/org/workspace identifiers in schemas, models and queries (tenant_id, organization_id, workspace_id)",
    "pii": "personal-data fields in schemas/models (email, phone, address, date_of_birth, national id numbers)",
    "cookies_session": "session middleware, Set-Cookie calls (res.cookie, set_cookie, cookies().set)",
    "jwt": "JWT libraries and sign/verify/decode calls",
    "password_auth": "password hashing libraries, password fields in models",
    "service": "a long-running HTTP server or background worker",
    "deploy_config": "Dockerfile, Procfile, fly.toml, vercel.json, netlify.toml, render.yaml, app.yaml, serverless.yml, Kubernetes/Helm, railway.json, cdk.json",
    "library": "a package published for reuse (package.json exports/main without an app framework, Python build backend without app framework)",
    "has_tests": "test files and test framework dependencies",
    "spa": "client-side component frameworks (React, Vue, Svelte, Angular, Solid) or full-stack frameworks rendering components",
    "e2e_tests": "Playwright/Cypress/Selenium dependencies or e2e directories",
}

CODE_SIGNAL_PATTERNS = {
    "http_server": re.compile(
        r"\bexpress\(\)|new\s+Hono\b|\bfastify\(|\bFastAPI\(|\bFlask\(__name__|@app\.(?:route|get|post)\b|"
        r"\bhttp\.createServer\(|\bhttp\.ListenAndServe\b|\bgin\.(?:Default|New)\(\)|\bNestFactory\.create|"
        r"\bnew\s+Koa\(\)|\buvicorn\.run\(|\bweb\.Application\(\)|\bBun\.serve\(|\bDeno\.serve\("),
    "payments": re.compile(r"api\.stripe\.com|api\.razorpay\.com|api(?:-m)?\.paypal\.com|checkout\.adyen\.com|api\.lemonsqueezy\.com|api\.paddle\.com"),
    "llm": re.compile(r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com|api\.mistral\.ai|api\.groq\.com|openrouter\.ai/api"),
    "webhooks": re.compile(r"""['"`/][\w/-]*webhooks?\b[\w/-]*['"`]|stripe-signature|x-hub-signature|svix-signature|X-Razorpay-Signature""", re.I),
    "llm_tools": re.compile(r"\btool_choice\b|\btools\s*=\s*\[|\bbind_tools\(|@tool\b|\btools:\s*\[|functionDeclarations"),
    "cookies_session": re.compile(r"\bres\.cookie\(|\.set_cookie\(|cookies\(\)\.set\(|SessionMiddleware|session\(\{|\bsetCookie\("),
    "file_upload": re.compile(r"\bUploadFile\b|multipart/form-data|getSignedUrl|generate_presigned_(?:url|post)|createPresignedPost|request\.files\b|req\.files?\b"),
    "auth": re.compile(r"OAuth2PasswordBearer|get_current_user|login_required|LoginRequiredMixin|passport\.(?:use|authenticate)|jwt\.(?:sign|verify|encode|decode)\(|"
                       r"getServerSession|requireAuth|@UseGuards|AuthGuard|currentUser\(|LoginManager\(|auth\(\)|clerkMiddleware|supabase\.auth"),
    "rag": re.compile(r"\bembeddings?\.create\(|\.embed_(?:query|documents)\(|similarity_search|vector_store|VectorStore"),
}
ENV_SIGNAL_PATTERNS = {
    "payments": re.compile(r"\b(?:STRIPE|RAZORPAY|PAYPAL|BRAINTREE|ADYEN|SQUARE|PADDLE|MOLLIE|LEMONSQUEEZY)_[A-Z_]+"),
    "llm": re.compile(r"\b(?:OPENAI|ANTHROPIC|GEMINI|GOOGLE_GENAI|MISTRAL|GROQ|COHERE|OPENROUTER)_API_KEY\b"),
    "database": re.compile(r"\b(?:DATABASE_URL|POSTGRES_[A-Z_]+|PG(?:HOST|USER|DATABASE)|MYSQL_[A-Z_]+|MONGO(?:DB)?_URI|MONGO_URL)\b"),
    "cache": re.compile(r"\bREDIS_URL\b|\bMEMCACHED_[A-Z_]+"),
}
SCHEMA_FILE_RE = re.compile(r"(schema\.prisma$|\.sql$|/models?\.py$|/models/[^/]+\.(?:py|ts|js|rb)$|/entities/[^/]+\.(?:ts|js|py|rb)$|schema\.(?:ts|js)$|/db/schema(?:/[^/]+)?\.(?:ts|js|py|rb)$)", re.I)
TENANT_RE = re.compile(r"\b(?:tenant_?id|tenantId|organization_?id|organizationId|org_?id|orgId|workspace_?id|workspaceId)\b")
PII_RE = re.compile(r"\b(?:email|phone(?:_?number)?|phoneNumber|address(?:_?line)?|date_?of_?birth|dob|ssn|passport_?number|aadhaar|pan_?number|national_?id)\b", re.I)
MIGRATION_PATH_RE = re.compile(
    r"(^|/)(prisma/migrations/.+\.sql|migrations/.+\.(sql|py|ts|js)|alembic/versions/.+\.py|db/migrate/.+\.rb|"
    r"supabase/migrations/.+\.sql|drizzle/.+\.sql|V\d+(_\d+)*__.+\.sql)$")
K8S_KIND_RE = re.compile(r"^kind:\s*(Deployment|StatefulSet|Pod|DaemonSet|Job|CronJob|ReplicaSet)\s*$", re.M)
DEPLOY_FILES = {"Procfile", "fly.toml", "vercel.json", "netlify.toml", "render.yaml", "app.yaml", "serverless.yml",
                "serverless.yaml", "railway.json", "railway.toml", "cdk.json", "template.yaml", "Chart.yaml",
                "skaffold.yaml", "apprunner.yaml", "app.json", "wrangler.toml", "amplify.yml", "firebase.json"}
CI_PATTERNS = [(re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"), "GitHub Actions"),
               (re.compile(r"(^|/)\.gitlab-ci\.yml$"), "GitLab CI"), (re.compile(r"^\.circleci/config\.ya?ml$"), "CircleCI"),
               (re.compile(r"(^|/)Jenkinsfile$"), "Jenkins"), (re.compile(r"(^|/)azure-pipelines\.ya?ml$"), "Azure Pipelines"),
               (re.compile(r"(^|/)bitbucket-pipelines\.yml$"), "Bitbucket Pipelines"), (re.compile(r"^\.buildkite/"), "Buildkite")]
MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt", "Pipfile", "setup.py", "go.mod", "Cargo.toml",
             "Gemfile", "composer.json", "pubspec.yaml", "pom.xml", "build.gradle", "build.gradle.kts", "mix.exs"}
LOCKFILES = {"package-lock.json": "npm", "yarn.lock": "yarn", "pnpm-lock.yaml": "pnpm", "bun.lockb": "bun", "bun.lock": "bun",
             "poetry.lock": "poetry", "uv.lock": "uv", "Pipfile.lock": "pipenv", "pdm.lock": "pdm", "go.sum": "go",
             "Cargo.lock": "cargo", "Gemfile.lock": "bundler", "composer.lock": "composer", "pubspec.lock": "pub",
             "mix.lock": "mix", "gradle.lockfile": "gradle"}

JS_IMPORT_RE = re.compile(r"""(?:from\s+|require\(\s*|import\(\s*|import\s+)['"]([^'"./][^'"]*)['"]""")
PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+(?:\s*,\s*[\w.]+)*))", re.M)
GO_IMPORT_RE = re.compile(r'"((?:github\.com|gorm\.io|go\.uber\.org|golang\.org)/[^"]+)"')


def _strip_strings(line: str) -> str:
    return re.sub(r"""(['"`])(?:\\.|(?!\1).)*\1""", '""', line)


def _js_root(spec: str) -> str:
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]


def parse_manifest(repo: Repo, rel: str) -> Dict[str, str]:
    """Return {dependency_name: version_spec} for a manifest. Best effort, never raises."""
    text = repo.read(rel) or ""
    name = Path(rel).name
    deps: Dict[str, str] = {}
    try:
        if name == "package.json":
            data = json.loads(text or "{}")
            for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                for k, v in (data.get(key) or {}).items():
                    deps[k] = str(v)
        elif name == "requirements.txt" or (name.startswith("requirements") and name.endswith(".txt")):
            for line in text.splitlines():
                line = line.split("#")[0].strip()
                m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*(.*)$", line)
                if m and not line.startswith("-"):
                    deps[re.sub(r"\[.*\]", "", m.group(1)).lower()] = m.group(2).strip() or "*"
        elif name == "pyproject.toml":
            for m in re.finditer(r"""['"]([A-Za-z0-9_.\-]+)(\[[^\]]*\])?\s*([<>=!~^][^'"]*)?['"]""",
                                 _toml_dependency_blocks(text)):
                deps[m.group(1).lower()] = (m.group(3) or "*").strip()
            for m in re.finditer(r"^([A-Za-z0-9_.\-]+)\s*=\s*(.+)$", _toml_section(text, "tool.poetry.dependencies")
                                 + "\n" + _toml_section(text, "tool.poetry.group.dev.dependencies"), re.M):
                if m.group(1).lower() != "python":
                    deps[m.group(1).lower()] = m.group(2).strip()
        elif name == "Pipfile":
            for sec in ("packages", "dev-packages"):
                for m in re.finditer(r"^([A-Za-z0-9_.\-]+)\s*=\s*(.+)$", _toml_section(text, sec), re.M):
                    deps[m.group(1).lower()] = m.group(2).strip()
        elif name == "go.mod":
            for m in re.finditer(r"^\s*(?:require\s+)?([\w./\-]+\.[\w./\-]+)\s+(v[\w.\-+]+)", text, re.M):
                deps[m.group(1)] = m.group(2)
        elif name == "Cargo.toml":
            for m in re.finditer(r"^([A-Za-z0-9_\-]+)\s*=\s*(.+)$", _toml_section(text, "dependencies"), re.M):
                deps[m.group(1)] = m.group(2).strip()
        elif name == "Gemfile":
            for m in re.finditer(r"""^\s*gem\s+['"]([^'"]+)['"](?:\s*,\s*['"]([^'"]+)['"])?""", text, re.M):
                deps[m.group(1)] = m.group(2) or "*"
        elif name == "composer.json":
            data = json.loads(text or "{}")
            for key in ("require", "require-dev"):
                deps.update({k: str(v) for k, v in (data.get(key) or {}).items()})
        elif name == "pubspec.yaml":
            block = re.search(r"^dependencies:\s*\n((?:[ \t]+.*\n?)*)", text, re.M)
            if block:
                for m in re.finditer(r"^[ \t]{2}([a-z0-9_]+):\s*(.*)$", block.group(1), re.M):
                    deps[m.group(1)] = m.group(2).strip() or "*"
            if re.search(r"^\s+flutter:\s*\n\s+sdk:\s*flutter", text, re.M):
                deps["flutter"] = "sdk"
        elif name in ("pom.xml",):
            for m in re.finditer(r"<artifactId>([^<]+)</artifactId>", text):
                deps[m.group(1)] = "*"
        elif name.startswith("build.gradle"):
            for m in re.finditer(r"""['"]([\w.\-]+):([\w.\-]+):([^'"]+)['"]""", text):
                deps[m.group(2)] = m.group(3)
        elif name == "setup.py":
            block = re.search(r"install_requires\s*=\s*\[(.*?)\]", text, re.S)
            if block:
                for m in re.finditer(r"""['"]([A-Za-z0-9_.\-]+)\s*([^'"]*)['"]""", block.group(1)):
                    deps[m.group(1).lower()] = m.group(2).strip() or "*"
    except (ValueError, AttributeError):  # best effort: a malformed manifest yields no dependencies
        pass
    return deps


def _toml_section(text: str, section: str) -> str:
    m = re.search(r"^\[" + re.escape(section) + r"\]\s*\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def _balanced_arrays(section: str) -> List[str]:
    """Bodies of `key = [ ... ]` arrays, honouring nested brackets such as extras (pkg[binary])."""
    out = []
    for m in re.finditer(r"^\s*[\w-]+\s*=\s*\[", section, re.M):
        depth, i = 1, m.end()
        while i < len(section) and depth:
            depth += {"[": 1, "]": -1}.get(section[i], 0)
            i += 1
        out.append(section[m.end():i - 1])
    return out


def _toml_dependency_blocks(text: str) -> str:
    blocks = _balanced_arrays(_toml_section(text, "project"))
    for sec in ("project.optional-dependencies", "dependency-groups"):
        blocks += _balanced_arrays(_toml_section(text, sec))
    return "\n".join(blocks)


def find_units(repo: Repo) -> List[str]:
    """Directories that hold a project manifest. '.' is always a unit."""
    dirs = set()
    for f in repo.files:
        p = Path(f)
        if p.name in MANIFESTS or (p.name.startswith("requirements") and p.suffix == ".txt") or p.suffix == ".csproj":
            d = str(p.parent).replace("\\", "/")
            if not is_fixture_path(d + "/") and not is_test_path(d + "/x") and not is_agent_meta_path(f):
                dirs.add(d)
    dirs.add(".")
    return sorted(dirs, key=lambda d: (d != ".", d))


def _files_for_unit(repo: Repo, unit: str, units: List[str]) -> List[str]:
    nested = [u for u in units if u != unit and (unit == "." or u.startswith(unit + "/"))]
    out = []
    for f in repo.files:
        if is_agent_meta_path(f):
            continue
        if unit != "." and not f.startswith(unit + "/"):
            continue
        if any(f.startswith(n + "/") for n in nested):
            continue
        out.append(f)
    return out


def _imports(repo: Repo, files: List[str]) -> Dict[str, List[Tuple[str, int]]]:
    """Map imported module/package name -> [(file, line)] (first few)."""
    found: Dict[str, List[Tuple[str, int]]] = defaultdict(list)
    for f in files:
        ext = Path(f).suffix.lower()
        text = repo.read(f)
        if not text:
            continue
        if ext in (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro"):
            for m in JS_IMPORT_RE.finditer(text):
                name = _js_root(m.group(1))
                if len(found[name]) < 3:
                    found[name].append((f, text.count("\n", 0, m.start()) + 1))
        elif ext == ".py":
            for m in PY_IMPORT_RE.finditer(text):
                mods = [m.group(1)] if m.group(1) else [x.strip().split(" ")[0] for x in m.group(2).split(",")]
                for mod in mods:
                    parts = mod.split(".")
                    for i in range(1, len(parts) + 1):
                        key = ".".join(parts[:i])
                        if len(found[key]) < 3:
                            found[key].append((f, text.count("\n", 0, m.start()) + 1))
        elif ext == ".go":
            for m in GO_IMPORT_RE.finditer(text):
                if len(found[m.group(1)]) < 3:
                    found[m.group(1)].append((f, text.count("\n", 0, m.start()) + 1))
    return found


class SignalSet:
    def __init__(self):
        self.data: Dict[str, Dict] = {}

    def add(self, name: str, strength: str, ev: Dict) -> None:
        cur = self.data.setdefault(name, {"strength": strength, "evidence": []})
        if strength == "strong":
            cur["strength"] = "strong"
        if len(cur["evidence"]) < 5:
            cur["evidence"].append(ev)

    def strength(self, name: str) -> Optional[str]:
        return self.data.get(name, {}).get("strength")

    def merge(self, other: "SignalSet") -> None:
        for k, v in other.data.items():
            for ev in v["evidence"]:
                self.add(k, v["strength"], ev)
            if v["strength"] == "strong":
                self.data[k]["strength"] = "strong"


def discover(root: str, repo: Optional[Repo] = None) -> Dict:
    repo = repo or Repo(root)
    units = find_units(repo)
    result = {
        "tool": "igotchu", "tool_version": TOOL_VERSION, "generated_at": now_iso(),
        "root": repo.root, "git": repo.git, "file_count": len(repo.files), "units": [],
    }
    all_signals = SignalSet()
    for unit in units:
        info = _discover_unit(repo, unit, units)
        if unit != "." or info["manifests"] or info["source_files"]:
            result["units"].append(info)
        for k, v in info["signals"].items():
            for ev in v["evidence"]:
                all_signals.add(k, v["strength"], ev)
    repo_sig = _repo_level_signals(repo)
    all_signals.merge(repo_sig)
    result["repo_signals"] = repo_sig.data
    result["signals"] = all_signals.data
    result["signals_not_found"] = {k: v for k, v in SIGNAL_INDICATORS.items() if k not in all_signals.data}
    result["monorepo"] = _monorepo_info(repo, result["units"])
    result["conventions"] = _conventions(repo, result["units"])
    result["ci"] = sorted({label for f in repo.files for pat, label in CI_PATTERNS if pat.search(f)})
    result["instruction_files"] = [f for f in repo.files if Path(f).name in (
        "CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules", "copilot-instructions.md", "CONTRIBUTING.md")
        or f.startswith(".cursor/rules/")][:20]
    result["docs"] = [f for f in repo.files if re.match(r"(?i)^(readme|architecture|docs/.*\.mdx?$|adr/|doc/adr)", f)][:30]
    return result


def _detect_global_noindex(
    repo: Repo,
    files: List[str],
    meta_files: List[str],
    seo_files: List[str],
    html: List[str],
    has_public_seo: bool,
) -> Optional[Tuple[str, str]]:
    """Detect app-wide noindex or Disallow: / directives identifying private/authenticated web apps."""
    header_cfgs = [
        f for f in files
        if re.search(r"(?:^|/)(?:next|nuxt)\.config\.\w+$|(?:^|/)(?:vercel\.json|middleware\.(?:t|j)s|_headers)$", f)
        and not is_test_path(f) and not is_fixture_path(f)
    ]
    for f in header_cfgs:
        t = repo.read(f) or ""
        if re.search(r"X-Robots-Tag", t, re.I) and re.search(r"\bnoindex\b", t, re.I):
            if re.search(r"source\s*:\s*['\"`]/(?:\(\.\*\)|:path|[*$])", t) or re.search(r"^/\*\s*$", t, re.M):
                return (f, "global X-Robots-Tag: noindex in headers config")
            if "middleware." in f and not re.search(r"pathname\.(?:startsWith|match|includes)\(['\"`]/(?:admin|dashboard|app|internal|preview)", t):
                return (f, "middleware sets X-Robots-Tag: noindex")
            if not re.search(r"source\s*:", t):
                return (f, "headers config sets X-Robots-Tag: noindex")

    root_shells = [
        f for f in meta_files
        if re.search(r"(?:^|/)(?:src/)?(?:app|pages)/(?:layout|_document|_app)\.(?:t|j)sx?$", f)
        or (not has_public_seo and re.search(r"(?:^|/)(?:layout|_document|_app)\.(?:t|j)sx?$", f))
    ] + html[:20]
    for f in root_shells:
        t = repo.read(f) or ""
        if (
            re.search(r"\brobots\s*:\s*\{[^}]{0,120}\bindex\s*:\s*false\b", t, re.S)
            or re.search(r"\brobots\s*:\s*['\"][^'\"]*noindex", t, re.I)
            or re.search(r"<meta\b[^>]+name\s*=\s*['\"]robots['\"][^>]+content\s*=\s*['\"][^'\"]*noindex", t, re.I)
            or re.search(r"<meta\b[^>]+content\s*=\s*['\"][^'\"]*noindex[^>]+name\s*=\s*['\"]robots['\"]", t, re.I)
        ):
            return (f, "root metadata sets robots noindex")

    for f in seo_files:
        t = repo.read(f) or ""
        if (f.endswith("robots.txt") and re.search(r"^disallow:\s*/\s*$", t, re.I | re.M)) or (
            re.search(r"robots\.(?:t|j)s$", f) and re.search(r"disallow\s*:\s*['\"]/\s*['\"]", t, re.I)
        ):
            return (f, "robots rules disallow root path (/)")
    return None


def _discover_unit(repo: Repo, unit: str, units: List[str]) -> Dict:
    files = _files_for_unit(repo, unit, units)
    base = "" if unit == "." else unit + "/"
    manifests = [f for f in files if "/" not in f[len(base):] and (Path(f).name in MANIFESTS or Path(f).suffix == ".csproj"
                 or (Path(f).name.startswith("requirements") and f.endswith(".txt")))]
    deps: Dict[str, Dict] = {}
    for m in manifests:
        for name, ver in parse_manifest(repo, m).items():
            deps.setdefault(name, {"version": ver, "manifest": m})
    lockfiles = [f for f in files if Path(f).name in LOCKFILES and "/" not in f[len(base):]]
    if unit == ".":
        lockfiles += [f for f in repo.files if Path(f).name in LOCKFILES and "/" not in f]
    source_set = set(repo.source_files(base.rstrip("/") or ""))
    sources = [f for f in files if f in source_set]
    tests = [f for f in files if is_test_path(f) and os.path.splitext(f)[1] in {".js", ".ts", ".tsx", ".jsx", ".py", ".go", ".rb", ".java", ".kt", ".rs", ".dart", ".mjs", ".cjs"}]
    imports = _imports(repo, sources)
    langs = Counter(LANG_BY_EXT[os.path.splitext(f)[1].lower()] for f in files if os.path.splitext(f)[1].lower() in LANG_BY_EXT)

    ui_files = [f for f in sources if os.path.splitext(f)[1] in (".jsx", ".tsx", ".vue", ".svelte", ".astro")]
    framework_cfg = [f for f in files if re.search(r"(?:^|/)(?:next|nuxt|astro|svelte|vite|gatsby|remix|vue)\.config\.\w+$|(?:^|/)gatsby-config\.\w+$", f)]
    sig = SignalSet()
    techs: Dict[str, List[Dict]] = defaultdict(list)
    for name, meta in deps.items():
        key = name if name in TECH else name.lower()
        if key not in TECH:
            continue
        category, label, pymod = TECH[key]
        used_at = imports.get(pymod or name) or imports.get(name) or imports.get(name.replace("-", "_"))
        if category in ("frontend_framework", "fullstack_framework", "ssg") and (ui_files or framework_cfg):
            used_at = used_at or [((ui_files or framework_cfg)[0], 1)]  # JSX transform / file-system routing need no import
        if name == "flutter" or category in ("testing", "e2e", "lint", "format", "types", "build_tool", "orm_tooling",
                                               "migrations_tool", "llm_eval", "mutation_testing", "load_testing", "a11y_testing"):
            used_at = used_at or [(meta["manifest"], 1)]  # tooling is "used" by being configured
        strength = "strong" if used_at else "weak"
        ev = evidence("file", f"{used_at[0][0]}:{used_at[0][1]}" if used_at else f"{meta['manifest']}:1",
                      note=f"{label} ({name} {meta['version']}) " + ("imported/used" if used_at else "declared, no import found"),
                      source="discover")
        techs[category].append({"name": name, "label": label, "version": meta["version"], "strength": strength,
                                "evidence": ev["ref"]})
        native_only = name in ("react", "react-dom") and "react-native" in deps and "react-dom" not in deps
        for s in CATEGORY_SIGNALS.get(category, []):
            if not (native_only and s == "frontend_web"):
                sig.add(s, strength, ev)
        if category in ("frontend_framework", "fullstack_framework") and not native_only and name not in ("react-dom",):
            sig.add("spa", strength, ev)

    src_text_files = [f for f in sources if os.path.splitext(f)[1] in {".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".py", ".go", ".rb", ".php", ".java", ".kt", ".rs"}]
    for s, pat in CODE_SIGNAL_PATTERNS.items():
        string_based = s in ("payments", "llm", "webhooks")  # provider hosts and route paths live inside strings
        n = 0
        for f in src_text_files:
            if n >= 3:
                break
            for i, line in enumerate(repo.lines(f), 1):
                if pat.search(line if string_based else _strip_strings(line)):
                    n += 1
                    sig.add(s, "strong", evidence("file", f"{f}:{i}", excerpt=line, note=f"{s} indicator in code", source="discover"))
                    if n >= 3:
                        break
    env_files = [f for f in files if Path(f).name.startswith(".env") or Path(f).name in ("docker-compose.yml", "docker-compose.yaml", "compose.yaml", "compose.yml")]
    for s, pat in ENV_SIGNAL_PATTERNS.items():
        for h in find_all(repo, src_text_files + env_files, pat, limit=2):
            sig.add(s, "weak", evidence("file", f"{h['file']}:{h['line']}", note=f"{s} env-var name only", source="discover"))
    # file-structure signals
    for f in files:
        if re.search(r"(^|/)(app|src/app)/.*route\.(t|j)sx?$|(^|/)pages/api/", f):
            sig.add("http_server", "strong", evidence("file", f + ":1", note="framework route handler file", source="discover"))
        if f.endswith(("index.html",)) and "/" not in f[len(base):].replace("public/", "").replace("src/", ""):
            sig.add("frontend_web", "strong", evidence("file", f + ":1", note="HTML entry point", source="discover"))
        if Path(f).suffix in (".jsx", ".tsx", ".vue", ".svelte", ".astro") and not is_test_path(f) and "react-native" not in deps:
            sig.add("frontend_web", "strong", evidence("file", f + ":1", note="UI component file", source="discover"))
        if MIGRATION_PATH_RE.search(f) or (re.search(r"/migrations/\d{4}_[^/]+\.py$", f)):
            sig.add("migrations", "strong", evidence("file", f + ":1", note="migration file", source="discover"))
            sig.add("database", "strong", evidence("file", f + ":1", note="migration file", source="discover"))
        if f.endswith("schema.prisma"):
            sig.add("database", "strong", evidence("file", f + ":1", note="Prisma schema", source="discover"))
            if re.search(r'provider\s*=\s*"postgres(ql)?"', repo.read(f) or ""):
                sig.add("postgres", "strong", evidence("file", f + ":1", note="Prisma postgres provider", source="discover"))
        if Path(f).name in ("AndroidManifest.xml", "Info.plist", "pubspec.yaml") or f.endswith(".xcodeproj/project.pbxproj"):
            sig.add("mobile", "strong", evidence("file", f + ":1", note="mobile platform file", source="discover"))
        if Path(f).name in ("dbt_project.yml",) or re.search(r"(^|/)dags/[^/]+\.py$", f):
            sig.add("data_pipeline", "strong", evidence("file", f + ":1", note="data pipeline definition", source="discover"))
        if re.search(r"(^|/)(content|posts|blog)/.+\.mdx?$", f):
            sig.add("content_site", "strong", evidence("file", f + ":1", note="content file", source="discover"))
        if Path(f).suffix == ".ipynb":
            sig.add("ml", "weak", evidence("file", f + ":1", note="notebook", source="discover"))
    for name in deps:
        if name in ("pg", "postgres", "psycopg2", "psycopg2-binary", "psycopg", "asyncpg", "github.com/jackc/pgx/v5", "@neondatabase/serverless"):
            sig.add("postgres", "strong" if sig.strength("database") == "strong" else "weak",
                    evidence("file", deps[name]["manifest"] + ":1", note=f"Postgres driver {name}", source="discover"))
    # schema-derived signals
    schema_files = [f for f in files if SCHEMA_FILE_RE.search(f)]
    for s, pat in (("multitenant", TENANT_RE), ("pii", PII_RE)):
        hits = find_all(repo, schema_files, pat, limit=3)
        for h in hits:
            sig.add(s, "strong", evidence("file", f"{h['file']}:{h['line']}", excerpt=h["text"], note=f"{s} field in schema/model", source="discover"))
        if not hits and s == "multitenant":
            for h in find_all(repo, src_text_files, pat, limit=2):
                sig.add(s, "weak", evidence("file", f"{h['file']}:{h['line']}", note="tenant identifier in code only", source="discover"))
    if (sig.strength("http_server") == "strong") or (sig.strength("background_jobs") == "strong"):
        sig.add("service", "strong", evidence("discovery", note="HTTP server or worker detected", source="discover"))
    elif sig.strength("http_server") or sig.strength("background_jobs"):
        sig.add("service", "weak", evidence("discovery", note="server/worker dependency declared but not observed in code", source="discover"))
    if tests or techs.get("testing"):
        sig.add("has_tests", "strong" if tests else "weak", evidence("discovery", note=f"{len(tests)} test files", source="discover"))
    if Path(unit).name and "package.json" in [Path(m).name for m in manifests]:
        raw_pkg = repo.read(base + "package.json")
        try:
            pkg = json.loads(raw_pkg or "{}") if raw_pkg else {}
        except ValueError:  # malformed or templated package.json: skip library signal check
            pkg = {}
        if isinstance(pkg, dict) and (pkg.get("exports") or pkg.get("main")) and not pkg.get("private") and not sig.strength("http_server") and not sig.strength("frontend_web"):
            sig.add("library", "weak", evidence("file", base + "package.json:1", note="package exports without app framework", source="discover"))
    if sources:
        sig.add("code", "strong", evidence("discovery", note=f"{len(sources)} source files", source="discover"))
    # Public, indexable pages vs intentional noindex apps: explicit SEO artifacts are strong; global noindex suppresses weak SSR heuristics.
    html = [f for f in files if f.endswith((".html", ".htm")) and not is_test_path(f) and not is_fixture_path(f)]
    seo_files = [f for f in files if re.search(r"(?:^|/)(?:public/|static/)?(?:robots\.txt|sitemap[^/]*\.xml)$|(?:^|/)app/(?:robots|sitemap)\.(?:t|j)s$|next-sitemap\.config", f)]
    meta_files = [f for f in files if re.search(r"(?:^|/)(?:app|pages)/(?:\([^)]+\)/|\[[^\]]+\]/)*(?:layout|page|_document|_app|index)\.(?:t|j)sx?$", f) and not is_test_path(f) and not is_fixture_path(f)]

    def _is_positive_seo_meta(text: str) -> bool:
        if re.search(r"\b(?:metadataBase|openGraph|alternates|NextSeo)\b|application/ld\+json", text):
            return True
        m_rob = re.search(r"\brobots\s*:\s*\{([^}]*)\}", text, re.S)
        return bool(m_rob and not re.search(r"\bindex\s*:\s*false\b", m_rob.group(1)))

    has_app_seo_metadata = any(_is_positive_seo_meta(repo.read(f) or "") for f in meta_files[:40])
    has_static_meta = (not sig.strength("spa")) and any(re.search(r'<meta\s+name=["\']description', repo.read(f) or "") for f in html[:50])
    non_disallow_seo = [
        f for f in seo_files
        if not (
            (f.endswith("robots.txt") and re.search(r"(?im)^disallow:\s*/\s*$", repo.read(f) or ""))
            or (re.search(r"robots\.(?:t|j)s$", f) and re.search(r"disallow\s*:\s*['\"]/\s*['\"]", repo.read(f) or ""))
        )
    ]
    noindex_ref = _detect_global_noindex(repo, files, meta_files, seo_files, html, bool(non_disallow_seo))
    if noindex_ref:
        sig.add("noindex_app", "strong", evidence("file", noindex_ref[0] + ":1", note=noindex_ref[1], source="discover"))
    if non_disallow_seo or has_app_seo_metadata or has_static_meta:
        ref_file = (non_disallow_seo or meta_files or html)[0]
        sig.add("content_site", "strong", evidence("file", ref_file + ":1", note="SEO artifacts (robots/sitemap/SEO metadata)", source="discover"))
    elif noindex_ref and not sig.strength("content_site"):
        pass  # Global noindex app without public SEO artifacts or content directories: leave content_site unset.
    elif html and not sig.strength("http_server"):
        sig.add("content_site", "weak", evidence("file", html[0] + ":1", note="static HTML pages (public site or internal tool?)", source="discover"))
    elif any(t["name"] in ("next", "nuxt", "astro", "@remix-run/react", "@sveltejs/kit", "gatsby") for ts in techs.values() for t in ts):
        sig.add("content_site", "weak", evidence("discovery", note="SSR/SSG framework: public indexable pages are possible but not confirmed", source="discover"))

    return {
        "path": unit, "name": _unit_name(repo, unit, manifests), "manifests": manifests,
        "lockfiles": sorted(set(lockfiles)), "languages": dict(langs.most_common(8)),
        "package_managers": sorted({LOCKFILES[Path(l).name] for l in lockfiles}),
        "technologies": dict(techs), "dependency_count": len(deps), "source_files": len(sources),
        "test_files": len(tests), "signals": sig.data, "commands": _commands(repo, base, manifests, deps),
        "kind": _unit_kind(sig),
    }


def _unit_name(repo: Repo, unit: str, manifests: List[str]) -> str:
    for m in manifests:
        if m.endswith("pyproject.toml"):
            mm = re.search(r'^name\s*=\s*["\']([^"\']+)', _toml_section(repo.read(m) or "", "project"), re.M)
            if mm:
                return mm.group(1)
        if m.endswith("package.json"):
            try:
                n = json.loads(repo.read(m) or "{}").get("name")
                if n:
                    return n
            except ValueError:  # malformed package.json: fall back to the directory name
                pass
    return Path(repo.root).name if unit == "." else unit


def _unit_kind(sig: SignalSet) -> str:
    s = lambda n: sig.strength(n) == "strong"
    if s("mobile"):
        return "mobile-app"
    if s("frontend_web") and s("http_server"):
        return "full-stack-app"
    if s("http_server"):
        return "backend-service"
    if s("frontend_web"):
        return "frontend-app"
    if s("data_pipeline"):
        return "data-pipeline"
    if s("ml") or s("llm"):
        return "ai-ml"
    if sig.strength("library"):
        return "library"
    return "unclassified"


def _commands(repo: Repo, base: str, manifests: List[str], deps: Dict) -> Dict[str, str]:
    cmds: Dict[str, str] = {}
    pkg_path = base + "package.json"
    if pkg_path in manifests:
        try:
            scripts = json.loads(repo.read(pkg_path) or "{}").get("scripts") or {}
        except ValueError:
            scripts = {}
        runner = "pnpm" if repo.exists(base + "pnpm-lock.yaml") else "yarn" if repo.exists(base + "yarn.lock") else "npm run"
        for key, names in (("test", ["test", "test:unit"]), ("lint", ["lint"]), ("typecheck", ["typecheck", "type-check", "tsc", "check-types"]),
                           ("build", ["build"]), ("format", ["format:check", "format"]), ("e2e", ["test:e2e", "e2e"])):
            for n in names:
                if n in scripts and not re.search(r"no test specified", scripts[n]):
                    cmds[key] = f"{runner} {n}"
                    break
    if any(Path(m).name in ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile") for m in manifests):
        if "pytest" in deps or repo.exists(base + "pytest.ini") or repo.exists(base + "conftest.py"):
            cmds.setdefault("test", "pytest")
        if "ruff" in deps:
            cmds.setdefault("lint", "ruff check .")
        if "mypy" in deps:
            cmds.setdefault("typecheck", "mypy .")
    if base + "go.mod" in manifests:
        cmds.setdefault("test", "go test ./...")
        cmds.setdefault("lint", "go vet ./...")
    if base + "Cargo.toml" in manifests:
        cmds.setdefault("test", "cargo test")
    mk = repo.read(base + "Makefile")
    if mk:
        for t in ("test", "lint", "check", "build"):
            if re.search(rf"^{t}:", mk, re.M):
                cmds.setdefault(t if t != "check" else "lint", f"make {t}")
    return cmds


def _repo_level_signals(repo: Repo) -> SignalSet:
    sig = SignalSet()
    for f in repo.files:
        name = Path(f).name
        if is_fixture_path(f) or is_agent_meta_path(f):
            continue
        if is_containerfile_path(f):
            sig.add("docker", "strong", evidence("file", f + ":1", note="container build file", source="discover"))
            sig.add("deploy_config", "strong", evidence("file", f + ":1", note="container build file", source="discover"))
        if name in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"):
            sig.add("docker", "strong", evidence("file", f + ":1", note="compose file", source="discover"))
            text = repo.read(f) or ""
            if re.search(r"image:\s*['\"]?(postgres|mysql|mariadb|mongo)", text):
                sig.add("database", "weak", evidence("file", f + ":1", note="database service in compose", source="discover"))
        if f.endswith(".tf"):
            sig.add("terraform", "strong", evidence("file", f + ":1", note="Terraform file", source="discover"))
        if name in DEPLOY_FILES:
            sig.add("deploy_config", "strong", evidence("file", f + ":1", note=f"deployment config {name}", source="discover"))
        if name == "Chart.yaml" or name == "kustomization.yaml":
            sig.add("kubernetes", "strong", evidence("file", f + ":1", note="Helm/Kustomize", source="discover"))
        if f.endswith((".yaml", ".yml")):
            text = repo.read(f) or ""
            if "apiVersion:" in text and K8S_KIND_RE.search(text):
                sig.add("kubernetes", "strong", evidence("file", f + ":1", note="Kubernetes workload manifest", source="discover"))
                sig.add("deploy_config", "strong", evidence("file", f + ":1", note="Kubernetes workload manifest", source="discover"))
        for pat, label in CI_PATTERNS:
            if pat.search(f):
                sig.add("ci", "strong", evidence("file", f + ":1", note=label, source="discover"))
                if label == "GitHub Actions":
                    sig.add("github_actions", "strong", evidence("file", f + ":1", note=label, source="discover"))
    return sig


def _monorepo_info(repo: Repo, units: List[Dict]) -> Dict:
    markers = [f for f in ("pnpm-workspace.yaml", "turbo.json", "nx.json", "lerna.json", "rush.json", "go.work") if repo.exists(f)]
    pkg = repo.read("package.json")
    if pkg:
        try:
            if json.loads(pkg).get("workspaces"):
                markers.append("package.json#workspaces")
        except ValueError:  # malformed package.json: not evidence of workspaces
            pass
    app_units = [u["path"] for u in units if u["path"] != "."]
    return {"is_monorepo": bool(markers) or len(app_units) > 1, "markers": markers, "units": [u["path"] for u in units]}


CONVENTION_CATEGORIES = ("http_client", "testing", "validation", "orm", "logging", "state_mgmt", "server_state", "auth", "lint", "e2e")


def _conventions(repo: Repo, units: List[Dict]) -> Dict:
    conflicts = []
    for u in units:
        for cat in CONVENTION_CATEGORIES:
            used = sorted({t["label"] for t in u["technologies"].get(cat, []) if t["strength"] == "strong"})
            if len(used) > 1:
                conflicts.append({"unit": u["path"], "category": cat, "technologies": used,
                                  "note": "Multiple libraries for the same concern; may be intentional (migration in progress) or accidental drift."})
    styles = Counter()
    for f in repo.source_files():
        stem = Path(f).stem.split(".")[0]
        if stem in ("index", "main", "__init__", "app", "page", "layout", "route", "conftest", "setup") or len(stem) < 3:
            continue
        if "-" in stem:
            styles["kebab-case"] += 1
        elif "_" in stem:
            styles["snake_case"] += 1
        elif stem[0].isupper():
            styles["PascalCase"] += 1
        elif any(c.isupper() for c in stem):
            styles["camelCase"] += 1
        else:
            styles["lowercase"] += 1
    total = sum(styles.values())
    naming = {"file_name_styles": dict(styles)}
    major = [k for k, v in styles.items() if total >= 10 and v / total >= 0.2 and k != "lowercase"]
    if len([m for m in major if m != "PascalCase"]) > 1:
        naming["mixed"] = True
        naming["note"] = "More than one file-naming style is common; confirm whether this is a convention per area (e.g., components vs utilities) or drift."
    return {"library_conflicts": conflicts, "naming": naming}


def summarize(d: Dict) -> str:
    """Human-readable summary used by `igc.py discover`."""
    lines = [f"Repository: {d['root']}", f"Files scanned: {d['file_count']}  git: {'yes' if d['git'].get('is_git') else 'no'}"
             + (f" ({d['git'].get('branch')}@{(d['git'].get('commit') or '')[:8]}{', dirty' if d['git'].get('dirty') else ''})" if d['git'].get('is_git') else "")]
    if d["monorepo"]["is_monorepo"]:
        lines.append(f"Monorepo: yes ({', '.join(d['monorepo']['markers']) or 'multiple manifests'})")
    for u in d["units"]:
        lines.append(f"\n== Unit: {u['path']}  [{u['kind']}]  name={u['name']}")
        lines.append(f"   languages: {', '.join(f'{k}({v})' for k, v in u['languages'].items()) or '-'}")
        lines.append(f"   package managers: {', '.join(u['package_managers']) or '-'}   lockfiles: {', '.join(u['lockfiles']) or 'none'}")
        for cat, items in sorted(u["technologies"].items()):
            lines.append(f"   {cat}: " + ", ".join(f"{t['label']}{'' if t['strength']=='strong' else ' (declared only)'}" for t in items))
        lines.append(f"   source files: {u['source_files']}  test files: {u['test_files']}")
        if u["commands"]:
            lines.append("   commands: " + "; ".join(f"{k}=`{v}`" for k, v in u["commands"].items()))
    strong = sorted(k for k, v in d["signals"].items() if v["strength"] == "strong")
    weak = sorted(k for k, v in d["signals"].items() if v["strength"] == "weak")
    lines.append(f"\nSignals (observed): {', '.join(strong) or '-'}")
    lines.append(f"Signals (weak/declared only — applicability uncertain): {', '.join(weak) or '-'}")
    lines.append(f"CI: {', '.join(d['ci']) or 'none found'}")
    if d["conventions"]["library_conflicts"]:
        lines.append("Convention conflicts:")
        for c in d["conventions"]["library_conflicts"]:
            lines.append(f"   {c['unit']}: {c['category']} -> {', '.join(c['technologies'])}")
    if d["conventions"]["naming"].get("mixed"):
        lines.append(f"Naming: mixed file-name styles {d['conventions']['naming']['file_name_styles']}")
    if d["instruction_files"]:
        lines.append(f"Existing agent/dev instruction files (do not modify without approval): {', '.join(d['instruction_files'])}")
    return "\n".join(lines)
