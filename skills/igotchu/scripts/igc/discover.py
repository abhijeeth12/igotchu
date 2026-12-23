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
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .util import (LANG_BY_EXT, Repo, evidence, extract_brace_block, find_all, is_agent_meta_path,
                   is_containerfile_path, is_doc_path, is_error_html_page, is_error_template, is_fixture_path,
                   is_generated_or_doc_html, is_non_app_path, is_test_path, now_iso, strip_code_and_html_comments,
                   strip_nested_braces, TOOL_VERSION)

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
    "connectrpc.com/connect": ("backend_framework", "ConnectRPC", None),
    "google.golang.org/grpc": ("backend_framework", "gRPC-Go", None),
    "github.com/grpc-ecosystem/grpc-gateway/v2": ("backend_framework", "gRPC-Gateway", None),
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
    "jose": ("auth_jwt", "jose", None), "next-auth": ("auth_jwt", "NextAuth/Auth.js", None),
    "@auth/core": ("auth_jwt", "Auth.js", None), "@boxyhq/saml-jackson": ("auth", "BoxyHQ SAML Jackson", None),
    "@boxyhq/saml20": ("auth", "BoxyHQ SAML 2.0", None), "@clerk/nextjs": ("auth", "Clerk", None),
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
    "github.com/golang-jwt/jwt/v5": ("auth_jwt", "golang-jwt/jwt v5", None),
    "github.com/golang-jwt/jwt/v4": ("auth_jwt", "golang-jwt/jwt v4", None),
    "github.com/golang-jwt/jwt": ("auth_jwt", "golang-jwt/jwt", None),
    "github.com/lestrrat-go/jwx": ("auth_jwt", "jwx", None),
    "github.com/lestrrat-go/jwx/v2": ("auth_jwt", "jwx v2", None),
    "golang.org/x/crypto": ("crypto", "Go x/crypto", None),
    "golang.org/x/oauth2": ("auth", "Go OAuth2", None),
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
    "github.com/modelcontextprotocol/go-sdk": ("llm_tools", "MCP Go SDK", None),
    "github.com/disintegration/imaging": ("image_parser", "imaging", None),
    "sharp": ("image_parser", "sharp", None),
    "@xmldom/xmldom": ("xml_parser", "@xmldom/xmldom", None),
    "fast-xml-parser": ("xml_parser", "fast-xml-parser", None),
    "github.com/yuin/goldmark": ("markdown_parser", "goldmark", None),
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
    # i18n / SEO / Commerce helpers
    "next-sitemap": ("seo", "next-sitemap", None), "next-seo": ("seo", "next-seo", None),
    "@nuxtjs/seo": ("seo", "Nuxt SEO", None), "nuxt-seo-kit": ("seo", "Nuxt SEO Kit", None),
    "@astrojs/sitemap": ("seo", "Astro Sitemap", None), "@astrojs/rss": ("seo", "Astro RSS", None),
    "sitemap": ("seo", "sitemap.js", None), "schema-dts": ("seo", "schema-dts", None),
    "gatsby-plugin-sitemap": ("seo", "Gatsby Sitemap", None), "gatsby-plugin-robots-txt": ("seo", "Gatsby Robots", None),
    "@vercel/og": ("seo", "Vercel OG", None), "satori": ("seo", "Satori OG", None),
    "@unhead/vue": ("seo", "Unhead", None), "@unhead/react": ("seo", "Unhead", None),
    "react-helmet": ("frontend_head", "React Helmet", None), "react-helmet-async": ("frontend_head", "React Helmet Async", None),
    "next-intl": ("i18n", "next-intl", None), "i18next": ("i18n", "i18next", None),
    "react-i18next": ("i18n", "react-i18next", None), "vue-i18n": ("i18n", "vue-i18n", None),
    "@inlang/paraglide-js": ("i18n", "Paraglide i18n", None), "@inlang/paraglide-sveltekit": ("i18n", "Paraglide SvelteKit", None),
    "django-modeltranslation": ("i18n", "django-modeltranslation", "modeltranslation"),
    "@shopify/hydrogen": ("ecommerce", "Shopify Hydrogen", None), "@medusajs/medusa": ("ecommerce", "Medusa", None),
    "@medusajs/js-sdk": ("ecommerce", "Medusa SDK", None), "saleor": ("ecommerce", "Saleor", "saleor"),
}

CATEGORY_SIGNALS = {
    "backend_framework": ["http_server"], "fullstack_framework": ["frontend_web", "http_server"],
    "frontend_framework": ["frontend_web"], "ssg": ["frontend_web", "content_site"], "cms": ["content_site"],
    "seo": ["content_site"], "i18n": ["i18n_site"], "ecommerce": ["ecommerce"],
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
    "content_site": "static site generators, CMS SDKs, content directories (content/, posts/, *.mdx), public SEO metadata/sitemaps",
    "noindex_app": "global X-Robots-Tag: noindex headers, root robots noindex metadata, or Disallow: / without public sitemap/content",
    "i18n_site": "i18n packages (next-intl, i18next, vue-i18n, paraglide), framework i18n/locales config, [locale] routes, hreflang alternates",
    "ecommerce": "e-commerce SDKs (Shopify Hydrogen, Medusa, Saleor), public catalog/product/shop routes, Product schema markup",
    "ssr_ssg": "SSR/SSG framework usage (Next.js, Nuxt, Astro, Remix, SvelteKit, Gatsby, Docusaurus, VitePress, Eleventy)",
    "csr_spa": "client-side SPA HTML shell (index.html with React/Vue/Svelte/Angular/Solid) without SSR/SSG framework",
    "structured_data": "JSON-LD application/ld+json blocks, schema-dts usage, Schema.org builders",
    "local_business": "LocalBusiness schema markup, store/location/branch route directories, PostalAddress/GeoCoordinates markup",
    "video_content": "non-decorative <video> elements, YouTube/Vimeo/Mux/Cloudflare Stream embeds, VideoObject schema",
    "hybrid_saas": "public content/SEO routes coexisting with authenticated/noindex app routes (/dashboard, /app, /admin)",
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
        r"\bnew\s+Koa\(\)|\buvicorn\.run\(|\bweb\.Application\(\)|\bBun\.serve\(|\bDeno\.serve\(|"
        r"\bhttp\.Handle(?:Func)?\(|\bconnect\.New\w*Handler\(|\bgrpc\.NewServer\(|\becho\.New\("),
    "payments": re.compile(r"api\.stripe\.com|api\.razorpay\.com|api(?:-m)?\.paypal\.com|checkout\.adyen\.com|api\.lemonsqueezy\.com|api\.paddle\.com"),
    "llm": re.compile(r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com|api\.mistral\.ai|api\.groq\.com|openrouter\.ai/api"),
    "webhooks": re.compile(r"""['"`/][\w/-]*webhooks?\b[\w/-]*['"`]|stripe-signature|x-hub-signature|svix-signature|X-Razorpay-Signature""", re.I),
    "llm_tools": re.compile(r"\btool_choice\b|\btools\s*=\s*\[|\bbind_tools\(|@tool\b|\btools:\s*\[|functionDeclarations|\bmcp\.NewServer\(|\bmcp\.AddTool\("),
    "cookies_session": re.compile(r"\bres\.cookie\(|\.set_cookie\(|cookies\(\)\.set\(|SessionMiddleware|session\(\{|\bsetCookie\(|http\.SetCookie\("),
    "file_upload": re.compile(r"\bUploadFile\b|multipart/form-data|getSignedUrl|generate_presigned_(?:url|post)|createPresignedPost|request\.files\b|req\.files?\b|FormFile\(|\bxssUnsafe(?:Mime)?Types\b"),
    "auth": re.compile(r"OAuth2PasswordBearer|get_current_user|login_required|LoginRequiredMixin|passport\.(?:use|authenticate)|jwt\.(?:sign|verify|encode|decode)\(|"
                       r"getServerSession|requireAuth|@UseGuards|AuthGuard|currentUser\(|LoginManager\(|auth\(\)|clerkMiddleware|supabase\.auth|getSession\("),
    "jwt": re.compile(r"\b(?:jwt\.(?:sign|verify|encode|decode)|jwtVerify|SignJWT|ParseWithClaims|NewWithClaims|getToken)\s*\(|next-auth/jwt"),
    "password_auth": re.compile(r"\bbcrypt\.(?:GenerateFromPassword|CompareHashAndPassword|hash(?:Sync)?|compare(?:Sync)?)|argon2\.(?:hash|verify)|Argon2Hasher|BcryptHasher|hashPassword|verifyPassword\b"),
    "rag": re.compile(r"\bembeddings?\.create\(|\.embed_(?:query|documents)\(|similarity_search|vector_store|VectorStore"),
}
ENV_SIGNAL_PATTERNS = {
    "payments": re.compile(r"\b(?:STRIPE|RAZORPAY|PAYPAL|BRAINTREE|ADYEN|SQUARE|PADDLE|MOLLIE|LEMONSQUEEZY)_[A-Z_]+"),
    "llm": re.compile(r"\b(?:OPENAI|ANTHROPIC|GEMINI|GOOGLE_GENAI|MISTRAL|GROQ|COHERE|OPENROUTER)_API_KEY\b"),
    "database": re.compile(r"\b(?:DATABASE_URL|POSTGRES_[A-Z_]+|PG(?:HOST|USER|DATABASE)|MYSQL_[A-Z_]+|MONGO(?:DB)?_URI|MONGO_URL)\b"),
    "cache": re.compile(r"\bREDIS_URL\b|\bMEMCACHED_[A-Z_]+"),
}
SCHEMA_FILE_RE = re.compile(r"(schema\.prisma$|\.sql$|/models?\.py$|/models/[^/]+\.(?:py|ts|js|rb)$|/entities/[^/]+\.(?:ts|js|py|rb)$|schema\.(?:ts|js)$|/db/schema(?:/[^/]+)?\.(?:ts|js|py|rb)$)", re.I)
TENANT_RE = re.compile(r"\b(?:tenant_?id|tenantId|organization_?id|organizationId|org_?id|orgId|workspace_?id|workspaceId|team_?id|teamId)\b|\bmodel\s+(?:Tenant|Organization|Workspace|Team)\b")
PII_RE = re.compile(r"\b(?:email|phone(?:_?number)?|phoneNumber|address(?:_?line)?|date_?of_?birth|dob|ssn|passport_?number|aadhaar|pan_?number|national_?id)\b", re.I)
MIGRATION_PATH_RE = re.compile(
    r"(^|/)(prisma/migrations/.+\.sql|migrations/.+\.(sql|py|ts|js)|alembic/versions/.+\.py|db/migrate/.+\.rb|"
    r"supabase/migrations/.+\.sql|drizzle/.+\.sql|V\d+(_\d+)*__.+\.sql)$")
K8S_KIND_RE = re.compile(r"^kind:\s*(Deployment|StatefulSet|Pod|DaemonSet|Job|CronJob|ReplicaSet)\s*$", re.M)
K8S_EXTRA_KIND_RE = re.compile(
    r"^kind:\s*(ValidatingWebhookConfiguration|MutatingWebhookConfiguration|ClusterRole|ClusterRoleBinding|Role|RoleBinding|NetworkPolicy|ServiceAccount)\s*$",
    re.M,
)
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
GO_IMPORT_RE = re.compile(r'"((?:github\.com|gorm\.io|go\.uber\.org|golang\.org|connectrpc\.com|google\.golang\.org|gopkg\.in)/[^"]+)"')


def _strip_strings(line: str) -> str:
    return re.sub(r"""(['"`])(?:\\.|(?!\1).)*\1""", '""', line)


def _js_root(spec: str) -> str:
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]


def parse_manifest_provenance(repo: Repo, rel: str) -> Tuple[Dict[str, str], Dict[str, Set[str]]]:
    """Return ({dependency_name: version_spec}, {dependency_name: set_of_manifest_sections}). Best effort, never raises."""
    text = repo.read(rel) or ""
    name = Path(rel).name
    deps: Dict[str, str] = {}
    sections: Dict[str, Set[str]] = defaultdict(set)
    try:
        if name == "package.json":
            data = json.loads(text or "{}")
            for key in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                for k, v in (data.get(key) or {}).items():
                    if k not in deps:
                        deps[k] = str(v)
                    sections[k].add(key)
            return deps, dict(sections)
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
    return deps, dict(sections)


def parse_manifest_detailed(repo: Repo, rel: str) -> Tuple[Dict[str, str], Set[str]]:
    """Return ({dependency_name: version_spec}, peer_only_names) for a manifest. Best effort, never raises."""
    deps, sections = parse_manifest_provenance(repo, rel)
    peer_only = {
        k for k, secs in sections.items()
        if "peerDependencies" in secs and not (secs & {"dependencies", "devDependencies", "optionalDependencies"})
    }
    return deps, peer_only


def parse_manifest(repo: Repo, rel: str) -> Dict[str, str]:
    """Return {dependency_name: version_spec} for a manifest. Best effort, never raises."""
    deps, _ = parse_manifest_detailed(repo, rel)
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
                mod = m.group(1)
                parts = mod.split("/")
                for k in (mod, "/".join(parts[:3]), "/".join(parts[:4])):
                    if k and len(found[k]) < 3 and (f, text.count("\n", 0, m.start()) + 1) not in found[k]:
                        found[k].append((f, text.count("\n", 0, m.start()) + 1))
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


def _enclosing_rule_block(text: str, key_pos: int) -> str:
    """Walk backward from a `source:`/`src:` key to its enclosing `{ ... }` object and return its full balanced body."""
    i = key_pos - 1
    depth = 0
    in_q: Optional[str] = None
    while i >= 0:
        ch = text[i]
        if in_q:
            if ch == in_q and (i == 0 or text[i - 1] != "\\"):
                in_q = None
        else:
            if ch in ("'", '"', "`"):
                in_q = ch
            elif ch == "}":
                depth += 1
            elif ch == "{":
                if depth == 0:
                    return extract_brace_block(text, i)
                depth -= 1
        i -= 1
    return ""


PUBLIC_SEO_ROLES = {"public_web", "static_html", "docs_site"}
UNIT_SCOPED_SEO_SIGNALS = {
    "content_site", "noindex_app", "i18n_site", "csr_spa", "ssr_ssg",
    "ecommerce", "structured_data", "local_business", "video_content", "hybrid_saas",
}


def unit_is_public_seo(unit_info: Dict) -> bool:
    """Authoritative single source of truth for whether a unit is a public SEO surface."""
    if not isinstance(unit_info, dict):
        return False
    prof = unit_info.get("seo_profile") or {}
    if "public_seo_eligible" in prof:
        return bool(prof["public_seo_eligible"])
    if "unit_role" in prof:
        return prof["unit_role"] in PUBLIC_SEO_ROLES
    # Backward-compatible fallback for synthetic test ledgers omitting public_seo_eligible/unit_role
    sigs = unit_info.get("signals") or {}
    content_sig = sigs.get("content_site")
    noindex_sig = sigs.get("noindex_app")
    content_st = content_sig.get("strength") if isinstance(content_sig, dict) else content_sig
    noindex_st = noindex_sig.get("strength") if isinstance(noindex_sig, dict) else noindex_sig
    arch = prof.get("archetype")
    if noindex_st == "strong" and content_st != "strong":
        return False
    if arch in ("private_app", "shared_package", "documentation"):
        return False
    if content_st == "strong":
        return True
    return prof.get("rendering_mode") == "static_html" and int(prof.get("public_route_templates") or 0) > 0


def public_seo_profiles(discovery: Dict) -> List[Dict]:
    """Return seo_profile objects belonging exclusively to eligible public SEO units."""
    return [
        u["seo_profile"]
        for u in (discovery.get("units") or [])
        if u.get("seo_profile") and unit_is_public_seo(u)
    ]


def owning_unit(rel_path: str, units: List[Dict]) -> Optional[Dict]:
    """Return the narrowest unit owning rel_path."""
    norm = rel_path.replace("\\", "/").lstrip("./")
    best: Optional[Dict] = None
    best_len = -1
    for u in units:
        up = (u.get("path") or ".").strip("./")
        if not up or up == ".":
            if best is None:
                best = u
                best_len = 0
        elif (norm == up or norm.startswith(up + "/")) and len(up) > best_len:
            best = u
            best_len = len(up)
    return best


def _unit_has_tech(unit_info: Optional[Dict], tech_name: str) -> bool:
    if not isinstance(unit_info, dict):
        return False
    target = tech_name.lower()
    for ts in (unit_info.get("technologies") or {}).values():
        for t in (ts if isinstance(ts, list) else []):
            if isinstance(t, dict) and str(t.get("name") or "").lower() == target:
                return True
            if isinstance(t, str) and target in t.lower():
                return True
    return False


def is_unit_doc_artifact(rel_path: str, discovery: Dict) -> bool:
    """True when rel_path sits inside a documentation folder of its owning unit (not a route or docs-unit source).

    Preserves legitimate web routes under app/pages/routes (e.g. src/app/docs/page.tsx),
    independent docs units (e.g. docs/package.json), and VitePress docs/ content/public files
    when the root unit is a standalone VitePress docs_site.
    """
    norm = rel_path.replace("\\", "/").lstrip("./")
    units = discovery.get("units") or []
    owner = owning_unit(norm, units)
    up = (owner.get("path") or ".").strip("./") if owner else ""
    if up and (norm == up or norm.startswith(up + "/")):
        unit_rel = norm[len(up) + 1:] if norm.startswith(up + "/") else ""
    else:
        unit_rel = norm
    if not unit_rel or not is_doc_path(unit_rel):
        return False
    # Preserve real web routes (e.g. src/app/docs/page.tsx) and public content/docs Markdown/MDX collections.
    if re.match(
        r"^(?:src/)?(?:app|pages|routes)/(?:[^/]+/)*docs?/.+\.(?:t|j)sx?$|"
        r"^(?:src/)?(?:app|pages|routes)/(?:[^/]+/)*docs?/.+\.(?:astro|svelte|vue)$|"
        r"^(?:src/)?content/docs?/.+\.mdx?$",
        unit_rel,
        re.I,
    ) and not re.search(r"(?:^|/)(?:api|migrations?|prisma)(?:/|$)|schema\.prisma$", unit_rel, re.I):
        return False
    prof = (owner.get("seo_profile") or {}) if owner else {}
    if prof.get("unit_role") == "docs_site" and unit_rel.startswith("docs/"):
        if prof.get("vitepress_docs_dir") or _unit_has_tech(owner, "vitepress"):
            if not re.search(r"(?:^|/)(?:migrations?|prisma)(?:/|$)|schema\.prisma$|\.sql$", unit_rel, re.I):
                return False
    return True


def is_path_in_public_seo_scope(rel_path: str, discovery: Dict) -> bool:
    """Authoritative filter determining whether rel_path belongs to a public SEO audit surface.

    Includes eligible public units and shared-package files imported by them.
    Excludes private noindex apps, private CSR dashboards, documentation/coverage HTML,
    documentation-directory artifacts, ambiguous units (when public units exist), and
    unimported shared packages.
    """
    if is_generated_or_doc_html(rel_path):
        return False
    if is_unit_doc_artifact(rel_path, discovery):
        return False
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm in set(discovery.get("public_shared_files") or []):
        return True
    units = discovery.get("units") or []
    if not units:
        return True
    owner = owning_unit(norm, units)
    if owner is None:
        return False
    if unit_is_public_seo(owner):
        prefixes = (owner.get("seo_profile") or {}).get("noindex_layout_prefixes") or []
        if prefixes and any(norm.startswith(p) for p in prefixes):
            return False
        return True
    # Preserve standalone ambiguous SSR unit inspection only when no confirmed public unit exists
    # and the unit is not explicitly private, a shared package, or an unclassified CSR SPA.
    prof = owner.get("seo_profile") or {}
    role = prof.get("unit_role")
    has_any_public = any(unit_is_public_seo(u) for u in units)
    if not has_any_public and role == "ambiguous" and prof.get("rendering_mode") != "csr_spa":
        prefixes = prof.get("noindex_layout_prefixes") or []
        if prefixes and any(norm.startswith(p) for p in prefixes):
            return False
        return True
    return False


_MODULE_SRC_EXTS = (".tsx", ".ts", ".jsx", ".js", ".mts", ".mjs", ".cjs", ".vue", ".svelte", ".astro")
_JS_TS_MAP_EXT = {".js": (".ts", ".tsx", ".js", ".jsx"), ".jsx": (".tsx", ".jsx"), ".mjs": (".mts", ".mjs"), ".cjs": (".cts", ".cjs")}


def _strip_jsonc(raw: str) -> str:
    """Strip // and /* */ comments outside JSON strings and drop trailing commas."""
    out: List[str] = []
    i, n = 0, len(raw)
    while i < n:
        ch = raw[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n:
                c2 = raw[i]
                out.append(c2)
                if c2 == "\\" and i + 1 < n:
                    out.append(raw[i + 1])
                    i += 2
                    continue
                if c2 == '"':
                    i += 1
                    break
                i += 1
            continue
        if raw.startswith("//", i):
            nl = raw.find("\n", i)
            i = n if nl == -1 else nl
            continue
        if raw.startswith("/*", i):
            end = raw.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        out.append(ch)
        i += 1
    return re.sub(r",\s*([}\]])", r"\1", "".join(out))


def load_tsconfig_aliases(repo: Repo, unit_base: str, cache: Optional[Dict[str, Tuple[str, List[Tuple[str, List[str]]]]]] = None) -> Tuple[str, List[Tuple[str, List[str]]]]:
    """Load compilerOptions baseUrl and paths from tsconfig.json/jsconfig.json (shallow extends supported)."""
    key = unit_base.strip("/")
    if cache is not None and key in cache:
        return cache[key]

    def _read_cfg(cfg_path: str, depth: int = 0) -> Tuple[str, List[Tuple[str, List[str]]]]:
        if depth > 4:
            return "", []
        raw = repo.read(cfg_path)
        if not raw:
            return "", []
        try:
            data = json.loads(_strip_jsonc(raw))
        except ValueError:
            return "", []
        if not isinstance(data, dict):
            return "", []
        cfg_dir = os.path.dirname(cfg_path).replace("\\", "/")
        base_url = ""
        paths_list: List[Tuple[str, List[str]]] = []
        ext = data.get("extends")
        if isinstance(ext, str) and ext.startswith("."):
            ext_path = os.path.normpath(os.path.join(cfg_dir, ext)).replace("\\", "/").lstrip("./")
            for cand in (ext_path, ext_path + ".json"):
                if repo.read(cand) is not None:
                    base_url, paths_list = _read_cfg(cand, depth + 1)
                    break
        co = data.get("compilerOptions") or {}
        if isinstance(co, dict):
            if isinstance(co.get("baseUrl"), str) and co["baseUrl"]:
                base_url = os.path.normpath(os.path.join(cfg_dir, co["baseUrl"])).replace("\\", "/").strip("./")
            raw_paths = co.get("paths")
            if isinstance(raw_paths, dict):
                anchor = base_url if base_url and base_url != "." else cfg_dir
                merged: Dict[str, List[str]] = dict(paths_list)
                for pat, targets in raw_paths.items():
                    if not isinstance(pat, str) or not isinstance(targets, list):
                        continue
                    norm_targets: List[str] = []
                    for t in targets:
                        if not isinstance(t, str):
                            continue
                        joined = os.path.normpath(os.path.join(anchor, t)).replace("\\", "/").lstrip("./")
                        norm_targets.append(joined)
                    if norm_targets:
                        merged[pat] = norm_targets
                paths_list = list(merged.items())
        return base_url, paths_list

    res: Tuple[str, List[Tuple[str, List[str]]]] = ("", [])
    search_bases = [key] if key else [""]
    if key:
        # Also allow root tsconfig.json fallback when unit tsconfig omits paths.
        search_bases.append("")
    merged_base = ""
    merged_paths: List[Tuple[str, List[str]]] = []
    seen_pats: Set[str] = set()
    for sb in search_bases:
        for fname in ("tsconfig.json", "jsconfig.json"):
            cpath = f"{sb}/{fname}" if sb else fname
            if repo.read(cpath) is None:
                continue
            bu, pl = _read_cfg(cpath)
            if bu and not merged_base:
                merged_base = bu
            for pat, tgs in pl:
                if pat not in seen_pats:
                    seen_pats.add(pat)
                    merged_paths.append((pat, tgs))
            break
    res = (merged_base, merged_paths)
    if cache is not None:
        cache[key] = res
    return res


def _extract_export_target(node: Any) -> Optional[str]:
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        for cond in ("source", "import", "default", "require"):
            if cond in node:
                hit = _extract_export_target(node[cond])
                if hit:
                    return hit
        for k, v in node.items():
            if k == "types":
                continue
            hit = _extract_export_target(v)
            if hit:
                return hit
    if isinstance(node, list):
        for item in node:
            hit = _extract_export_target(item)
            if hit:
                return hit
    return None


def _resolve_package_exports(pkg_json: Dict[str, Any], subpath: str) -> List[str]:
    exports = pkg_json.get("exports")
    if not exports:
        return []
    targets: List[str] = []
    norm_key = "." if not subpath else "./" + subpath.lstrip("./")
    if isinstance(exports, str):
        if norm_key == ".":
            targets.append(exports)
    elif isinstance(exports, dict):
        # Conditional root exports map (no "./" keys)
        if not any(k.startswith("./") or k == "." for k in exports):
            if norm_key == ".":
                hit = _extract_export_target(exports)
                if hit:
                    targets.append(hit)
        else:
            if norm_key in exports:
                hit = _extract_export_target(exports[norm_key])
                if hit:
                    targets.append(hit)
            else:
                for pat, val in exports.items():
                    if "*" in pat and norm_key.startswith(pat.split("*", 1)[0]):
                        pre, post = pat.split("*", 1)
                        if post and not norm_key.endswith(post):
                            continue
                        mid = norm_key[len(pre): len(norm_key) - len(post) if post else len(norm_key)]
                        raw_t = _extract_export_target(val)
                        if raw_t:
                            targets.append(raw_t.replace("*", mid))
    return [t.lstrip("./") for t in targets if isinstance(t, str) and t]


def resolve_rel_module(repo: Repo, base_dir: str, rel_spec: str) -> List[str]:
    norm = os.path.normpath(os.path.join(base_dir, rel_spec)).replace("\\", "/").lstrip("./")
    candidates: List[str] = [norm]
    root_no_ext, ext = os.path.splitext(norm)
    if ext in _JS_TS_MAP_EXT:
        for alt in _JS_TS_MAP_EXT[ext]:
            candidates.append(root_no_ext + alt)
    for e in _MODULE_SRC_EXTS:
        candidates.append(norm + e)
    for e in _MODULE_SRC_EXTS:
        candidates.append(norm + "/index" + e)
    hits: List[str] = []
    for o in candidates:
        if o and not o.startswith("../") and repo.read(o) is not None and o not in hits:
            hits.append(o)
    return hits


def build_workspace_pkg_index(repo: Repo, unit_infos: Optional[List[Dict]] = None) -> Tuple[Dict[str, str], Dict[str, Dict[str, Any]]]:
    """Index workspace package names to directory paths and parsed package.json objects."""
    pkg_by_name: Dict[str, str] = {}
    pkg_meta: Dict[str, Dict[str, Any]] = {}
    dirs: List[str] = []
    if unit_infos:
        dirs = [u["path"].strip("/") for u in unit_infos if u.get("path") not in (None, "", ".")]
    else:
        for f in repo.files:
            if f.endswith("/package.json") and "/node_modules/" not in f:
                dirs.append(os.path.dirname(f))
    for up in dict.fromkeys(dirs):
        raw_pkg = repo.read(f"{up}/package.json")
        if not raw_pkg:
            continue
        try:
            pj = json.loads(raw_pkg)
        except ValueError:
            continue
        if not isinstance(pj, dict):
            continue
        pname = pj.get("name")
        if isinstance(pname, str) and pname:
            pkg_by_name[pname] = up
            pkg_meta[up] = pj
    return pkg_by_name, pkg_meta


def resolve_module_spec(
    repo: Repo,
    from_file: str,
    spec: str,
    unit_base: str,
    pkg_by_name: Dict[str, str],
    pkg_meta: Dict[str, Dict[str, Any]],
    tsconfig_cache: Dict[str, Tuple[str, List[Tuple[str, List[str]]]]],
) -> List[str]:
    """Resolve relative, workspace package (with exports), and tsconfig path alias imports."""
    if not spec or spec.startswith(("http://", "https://", "data:", "node:")):
        return []
    fdir = os.path.dirname(from_file).replace("\\", "/")
    if spec.startswith("."):
        return resolve_rel_module(repo, fdir, spec)
    if spec.startswith("/") and not spec.startswith("//"):
        return resolve_rel_module(repo, unit_base, spec.lstrip("/"))

    hits: List[str] = []
    # 1. Workspace package name import (@acme/ui or @acme/ui/Card)
    matched_pkg: Optional[str] = None
    sub_pkg = ""
    for pname, pdir_u in pkg_by_name.items():
        if spec == pname or spec.startswith(pname + "/"):
            matched_pkg = pdir_u
            sub_pkg = spec[len(pname):].lstrip("/")
            break
    if matched_pkg:
        pj = pkg_meta.get(matched_pkg) or {}
        exp_targets = _resolve_package_exports(pj, sub_pkg)
        for et in exp_targets:
            hits.extend(resolve_rel_module(repo, matched_pkg, et))
            # If export points to dist/*.js, also probe matching src/* source file.
            if et.startswith(("dist/", "build/")):
                src_alt = re.sub(r"^(?:dist|build)/", "src/", et)
                hits.extend(resolve_rel_module(repo, matched_pkg, src_alt))
        if sub_pkg:
            for base_sub in (sub_pkg, f"src/{sub_pkg}"):
                hits.extend(resolve_rel_module(repo, matched_pkg, base_sub))
        else:
            for k in ("source", "module", "main"):
                val = pj.get(k)
                if isinstance(val, str) and val:
                    rel_e = val.lstrip("./")
                    hits.extend(resolve_rel_module(repo, matched_pkg, rel_e))
                    if rel_e.startswith(("dist/", "build/")):
                        hits.extend(resolve_rel_module(repo, matched_pkg, re.sub(r"^(?:dist|build)/", "src/", rel_e)))
            for fallback_e in ("src/index", "index", "src/components/index"):
                hits.extend(resolve_rel_module(repo, matched_pkg, fallback_e))
        return list(dict.fromkeys(hits))

    # 2. tsconfig.json / jsconfig.json paths aliases and baseUrl
    base_url, path_rules = load_tsconfig_aliases(repo, unit_base, tsconfig_cache)
    for pat, targets in path_rules:
        if pat == spec:
            for t in targets:
                hits.extend(resolve_rel_module(repo, "", t))
        elif "*" in pat:
            pre, post = pat.split("*", 1)
            if spec.startswith(pre) and (not post or spec.endswith(post)):
                mid = spec[len(pre): len(spec) - len(post) if post else len(spec)]
                for t in targets:
                    hits.extend(resolve_rel_module(repo, "", t.replace("*", mid)))
    if not hits and base_url and base_url != ".":
        hits.extend(resolve_rel_module(repo, base_url, spec))
    # 3. Convention fallback for `@/` and `~/` aliases when tsconfig/jsconfig omits paths
    if not hits and spec.startswith(("@/", "~/")):
        sub = spec[2:].lstrip("/")
        roots = [f"{unit_base}/src" if unit_base else "src", unit_base, "src", ""]
        for r in dict.fromkeys(roots):
            hits.extend(resolve_rel_module(repo, r, sub))
    return list(dict.fromkeys(hits))


def _parse_js_deps(clean_txt: str) -> Tuple[List[Tuple[str, Optional[Set[str]]]], List[Tuple[str, bool, Optional[Dict[str, str]]]]]:
    """Parse JS/TS static imports, dynamic imports, requires, and re-exports (multiline safe)."""
    imports: List[Tuple[str, Optional[Set[str]]]] = []
    reexports: List[Tuple[str, bool, Optional[Dict[str, str]]]] = []
    covered_spans: List[Tuple[int, int]] = []

    # 1. Re-exports: export * from '...', export { A, B as C } from '...'
    for em in re.finditer(r"""\bexport\s+(?:type\s+)?(\*(?:\s+as\s+[A-Za-z_$][\w$]*)?|\{([^}]*)\})\s+from\s+(['"])([^'"]+)\3""", clean_txt, re.S):
        covered_spans.append((em.start(), em.end()))
        spec = em.group(4)
        if em.group(1).startswith("*"):
            reexports.append((spec, True, None))
        else:
            mapping: Dict[str, str] = {}
            for raw_item in (em.group(2) or "").split(","):
                item = re.sub(r"^\s*type\s+", "", raw_item.strip())
                if not item:
                    continue
                if re.search(r"\s+as\s+", item):
                    local_n, exp_n = re.split(r"\s+as\s+", item, maxsplit=1)
                    mapping[exp_n.strip()] = local_n.strip()
                else:
                    mapping[item] = item
            reexports.append((spec, False, mapping))

    # 2. Static imports: import [Def,] [{ A, B as C } | * as NS] from 'spec'
    for im in re.finditer(r"""\bimport\s+(?:type\s+)?([\s\S]*?)\s+from\s+(['"])([^'"]+)\2""", clean_txt):
        clause = im.group(1).strip()
        # Guard against matching across statements (e.g., stray 'import' before ';')
        if ";" in clause or "\n\n" in clause:
            continue
        covered_spans.append((im.start(), im.end()))
        spec = im.group(3)
        if re.search(r"\*\s+as\s+", clause):
            imports.append((spec, None))
            continue
        names: Set[str] = set()
        brace_m = re.search(r"\{([^}]*)\}", clause, re.S)
        if brace_m:
            for raw_item in brace_m.group(1).split(","):
                item = re.sub(r"^\s*type\s+", "", raw_item.strip())
                if not item:
                    continue
                local_src = re.split(r"\s+as\s+", item, maxsplit=1)[0].strip()
                if local_src:
                    names.add(local_src)
        outside = re.sub(r"\{[^}]*\}", "", clause, flags=re.S).strip(" ,")
        if outside:
            names.add("default")
        imports.append((spec, names or None))

    def _in_covered(pos: int) -> bool:
        return any(s <= pos < e for s, e in covered_spans)

    # 3. Dynamic import('...'), require('...'), side-effect import '...'
    for dm in re.finditer(r"""(?:\bimport\s*\(\s*|\brequire\s*\(\s*|\bimport\s+)(['"])([^'"]+)\1""", clean_txt):
        if _in_covered(dm.start()):
            continue
        imports.append((dm.group(2), None))
    return imports, reexports


def resolve_imported_ui_files(
    repo: Repo,
    from_file: str,
    unit_base: str,
    pkg_by_name: Optional[Dict[str, str]] = None,
    pkg_meta: Optional[Dict[str, Dict[str, Any]]] = None,
    tsconfig_cache: Optional[Dict[str, Tuple[str, List[Tuple[str, List[str]]]]]] = None,
    *,
    max_depth: int = 6,
    max_files: int = 24,
) -> List[str]:
    """Transitively resolve UI/component files imported by `from_file` with cycle and barrel support."""
    if pkg_by_name is None or pkg_meta is None:
        pkg_by_name, pkg_meta = build_workspace_pkg_index(repo)
    ts_cache = tsconfig_cache if tsconfig_cache is not None else {}
    raw = repo.read(from_file) or ""
    clean = strip_code_and_html_comments(raw)
    root_imports, _ = _parse_js_deps(clean)
    queue: deque[Tuple[str, Optional[Set[str]], int]] = deque()
    visited: Set[Tuple[str, Optional[Tuple[str, ...]]]] = set()
    out: List[str] = []

    def _enqueue(fpath: str, needed: Optional[Set[str]], depth: int) -> None:
        if depth > max_depth or len(out) >= max_files:
            return
        if is_test_path(fpath) or is_fixture_path(fpath):
            return
        key = (fpath, tuple(sorted(needed)) if needed is not None else None)
        if key in visited or (fpath, None) in visited:
            return
        visited.add(key)
        queue.append((fpath, needed, depth))

    for spec, names in root_imports:
        for tgt in resolve_module_spec(repo, from_file, spec, unit_base, pkg_by_name, pkg_meta, ts_cache):
            _enqueue(tgt, names, 1)

    while queue and len(out) < max_files:
        cur, needed, depth = queue.popleft()
        cur_txt = strip_code_and_html_comments(repo.read(cur) or "")
        cur_imports, cur_reexports = _parse_js_deps(cur_txt)
        cur_unit_base = os.path.dirname(cur).replace("\\", "/")
        for pname, pdir_u in pkg_by_name.items():
            if cur == pdir_u or cur.startswith(pdir_u + "/"):
                cur_unit_base = pdir_u
                break
        else:
            cur_unit_base = unit_base

        # If this looks like a pure barrel, selectively follow only matched re-exports.
        has_local_body = bool(re.search(r"\b(?:function|class|const|let|var)\s+[A-Za-z_$]|<[A-Za-z]", cur_txt))
        is_pure_barrel = bool(cur_reexports) and not has_local_body
        if cur not in out and not is_pure_barrel:
            out.append(cur)
        elif cur not in out and needed is None:
            out.append(cur)

        for spec, is_star, mapping in cur_reexports:
            next_needed: Optional[Set[str]] = needed
            if not is_star and mapping is not None:
                if needed is not None:
                    matched_locals = {mapping[n] for n in needed if n in mapping}
                    if not matched_locals:
                        continue
                    next_needed = matched_locals
                else:
                    next_needed = set(mapping.values())
            for tgt in resolve_module_spec(repo, cur, spec, cur_unit_base, pkg_by_name, pkg_meta, ts_cache):
                _enqueue(tgt, next_needed, depth + 1)

        # Follow internal imports of matched non-barrel component files transitively.
        if not is_pure_barrel:
            for spec, names in cur_imports:
                for tgt in resolve_module_spec(repo, cur, spec, cur_unit_base, pkg_by_name, pkg_meta, ts_cache):
                    _enqueue(tgt, names, depth + 1)
    return out


def _resolve_public_shared_files(repo: Repo, unit_infos: List[Dict]) -> Tuple[Set[str], Dict[str, List[str]]]:
    """Trace shared-package files demonstrably imported by eligible public SEO units."""
    shared_units = [
        u for u in unit_infos
        if (u.get("seo_profile") or {}).get("unit_role") == "shared_package" and u.get("path") not in (None, "", ".")
    ]
    pub_units = [u for u in unit_infos if unit_is_public_seo(u)]
    if not shared_units or not pub_units:
        return set(), {}

    pkg_by_name, pkg_meta = build_workspace_pkg_index(repo, shared_units)
    shared_paths = tuple(u["path"].strip("/") + "/" for u in shared_units)
    ts_cache: Dict[str, Tuple[str, List[Tuple[str, List[str]]]]] = {}

    def _in_shared(path: str) -> bool:
        return any(path.startswith(sp) for sp in shared_paths)

    def _owner_shared_base(path: str) -> str:
        for sp in shared_paths:
            if path.startswith(sp):
                return sp.rstrip("/")
        return ""

    all_shared: Set[str] = set()
    by_pub_unit: Dict[str, List[str]] = {}
    for pu in pub_units:
        pup = pu["path"]
        unit_base = "" if pup == "." else pup.strip("/")
        pub_files = [
            f for f in repo.source_files(unit_base)
            if not is_test_path(f) and not is_fixture_path(f)
        ]
        # Skip files belonging to nested child units when pup == '.'
        if pup == ".":
            child_pfx = tuple(u["path"].rstrip("/") + "/" for u in unit_infos if u["path"] != ".")
            pub_files = [f for f in pub_files if not f.startswith(child_pfx)]
        ni_pfx = tuple((pu.get("seo_profile") or {}).get("noindex_layout_prefixes") or [])
        if ni_pfx:
            pub_files = [f for f in pub_files if not f.startswith(ni_pfx)]

        pub_hits: List[str] = []
        queue: deque[Tuple[str, Optional[Set[str]], int]] = deque()
        visited: Set[Tuple[str, Optional[Tuple[str, ...]]]] = set()

        def _enqueue(fpath: str, needed: Optional[Set[str]], depth: int) -> None:
            if depth > 8 or not _in_shared(fpath) or len(pub_hits) >= 128:
                return
            if is_test_path(fpath) or is_fixture_path(fpath):
                return
            key = (fpath, tuple(sorted(needed)) if needed is not None else None)
            if key in visited or (fpath, None) in visited:
                return
            visited.add(key)
            queue.append((fpath, needed, depth))

        for pf in pub_files:
            ptxt = strip_code_and_html_comments(repo.read(pf) or "")
            p_imports, _ = _parse_js_deps(ptxt)
            for spec, names in p_imports:
                for tgt in resolve_module_spec(repo, pf, spec, unit_base, pkg_by_name, pkg_meta, ts_cache):
                    _enqueue(tgt, names, 0)

        while queue:
            cur, needed, depth = queue.popleft()
            if cur not in pub_hits:
                pub_hits.append(cur)
                all_shared.add(cur)
            cur_txt = strip_code_and_html_comments(repo.read(cur) or "")
            cur_imports, cur_reexports = _parse_js_deps(cur_txt)
            cur_base = _owner_shared_base(cur)

            for spec, is_star, mapping in cur_reexports:
                next_needed: Optional[Set[str]] = needed
                if not is_star and mapping is not None:
                    if needed is not None:
                        matched_locals = {mapping[n] for n in needed if n in mapping}
                        if not matched_locals:
                            continue
                        next_needed = matched_locals
                    else:
                        next_needed = set(mapping.values())
                for tgt in resolve_module_spec(repo, cur, spec, cur_base, pkg_by_name, pkg_meta, ts_cache):
                    _enqueue(tgt, next_needed, depth + 1)

            # Follow imports inside reached implementation files (skipping pure barrel re-export-only lines).
            has_local_def = bool(re.search(r"\b(?:function|class|const|let|var|return)\b|<[A-Za-z]", cur_txt))
            if needed is None or has_local_def:
                for spec, names in cur_imports:
                    for tgt in resolve_module_spec(repo, cur, spec, cur_base, pkg_by_name, pkg_meta, ts_cache):
                        _enqueue(tgt, names, depth + 1)
        if pub_hits:
            by_pub_unit[pup] = pub_hits
    return all_shared, by_pub_unit


def discover(root: str, repo: Optional[Repo] = None) -> Dict:
    repo = repo or Repo(root)
    units = find_units(repo)
    result = {
        "tool": "igotchu", "tool_version": TOOL_VERSION, "generated_at": now_iso(),
        "root": repo.root, "git": repo.git, "file_count": len(repo.files), "units": [],
    }
    all_signals = SignalSet()
    unit_infos: List[Dict] = []
    for unit in units:
        info = _discover_unit(repo, unit, units)
        unit_infos.append(info)
        sp = info.get("seo_profile") or {}
        has_public_html = sp.get("unit_role") == "static_html" and (sp.get("public_route_templates") or 0) > 0
        if unit != "." or info["manifests"] or info["source_files"] or has_public_html or sp.get("seo_artifacts"):
            result["units"].append(info)

    # Resolve cross-unit shared package imports used by eligible public units.
    public_shared_files, pub_shared_by_unit = _resolve_public_shared_files(repo, unit_infos)
    result["public_shared_files"] = sorted(public_shared_files)
    if pub_shared_by_unit:
        for info in unit_infos:
            used_shared = pub_shared_by_unit.get(info["path"])
            if not used_shared:
                continue
            info["seo_profile"]["imported_shared_files"] = used_shared
            unit_sig = info["signals"]
            for sf in used_shared:
                stxt = repo.read(sf) or ""
                if re.search(r"application/ld\+json", stxt):
                    unit_sig.setdefault("structured_data", {"strength": "strong", "evidence": []})
                    unit_sig["structured_data"]["strength"] = "strong"
                    unit_sig["structured_data"]["evidence"].append(
                        evidence("file", sf + ":1", note="JSON-LD structured data in shared component imported by public unit", source="discover")
                    )
                if re.search(r"""['"]LocalBusiness['"]|PostalAddress|OpeningHoursSpecification""", stxt):
                    unit_sig.setdefault("local_business", {"strength": "strong", "evidence": []})
                    unit_sig["local_business"]["strength"] = "strong"
                    unit_sig["local_business"]["evidence"].append(
                        evidence("file", sf + ":1", note="LocalBusiness schema in shared component imported by public unit", source="discover")
                    )
                if re.search(r"""['"]Product['"]""", stxt) and re.search(r"application/ld\+json|schema\.org", stxt):
                    unit_sig.setdefault("ecommerce", {"strength": "strong", "evidence": []})
                    unit_sig["ecommerce"]["strength"] = "strong"
                    unit_sig["ecommerce"]["evidence"].append(
                        evidence("file", sf + ":1", note="Product schema in shared component imported by public unit", source="discover")
                    )
                if re.search(r"""['"]VideoObject['"]|youtube\.com/embed|player\.vimeo\.com|stream\.mux\.com|videodelivery\.net""", stxt):
                    unit_sig.setdefault("video_content", {"strength": "strong", "evidence": []})
                    unit_sig["video_content"]["strength"] = "strong"
                    unit_sig["video_content"]["evidence"].append(
                        evidence("file", sf + ":1", note="Embedded video/VideoObject in shared component imported by public unit", source="discover")
                    )

    # Monorepo isolation: use authoritative unit_is_public_seo classification so private noindex apps,
    # private CSR dashboards, unimported shared packages, and ambiguous sub-units cannot leak any
    # unit-scoped SEO signal (including hybrid_saas, csr_spa, i18n_site, structured_data, etc.)
    # into unrelated public units or repo-wide SEO signals.
    public_seo_units = [u for u in unit_infos if unit_is_public_seo(u)]
    has_any_private_noindex = any((u["signals"].get("noindex_app") or {}).get("strength") == "strong" for u in unit_infos)
    suppress_repo_noindex = bool(public_seo_units and has_any_private_noindex)

    for info in unit_infos:
        is_pub = unit_is_public_seo(info)
        role = (info.get("seo_profile") or {}).get("unit_role")
        for k, v in info["signals"].items():
            if k in UNIT_SCOPED_SEO_SIGNALS:
                if public_seo_units:
                    if not is_pub:
                        continue
                else:
                    # Without any public SEO unit, still block shared_package and private_csr_app
                    # from fabricating public/SPA SEO signals at repository level.
                    if role in ("shared_package", "private_csr_app") and k != "noindex_app":
                        continue
                    if role == "ambiguous" and k in ("content_site", "csr_spa", "ssr_ssg") and v["strength"] == "strong":
                        continue
            for ev in v["evidence"]:
                all_signals.add(k, v["strength"], ev)

    if suppress_repo_noindex:
        all_signals.data.pop("noindex_app", None)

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


def _strip_js_comments(text: str) -> str:
    """Remove JS/TS comments outside string literals and inline JSX text while keeping line numbers."""
    return strip_code_and_html_comments(text, is_html=False)


def _strip_html_comments(text: str) -> str:
    """Remove HTML comments while preserving line numbers."""
    return strip_code_and_html_comments(text, is_html=True)


def _find_robots_noindex_matches(clean_text: str) -> List[int]:
    """Return character offsets of robots noindex directives outside comments."""
    hits: List[int] = []
    for m in re.finditer(
        r"<meta\b[^>]+name\s*=\s*['\"]robots['\"][^>]+content\s*=\s*['\"][^'\"]*noindex"
        r"|<meta\b[^>]+content\s*=\s*['\"][^'\"]*noindex[^>]+name\s*=\s*['\"]robots['\"]"
        r"|\brobots\s*:\s*['\"][^'\"]*noindex",
        clean_text,
        re.I,
    ):
        hits.append(m.start())
    for m in re.finditer(r"\brobots\s*:\s*\{", clean_text):
        top_body = strip_nested_braces(extract_brace_block(clean_text, m.end() - 1))
        if re.search(r"\bindex\s*:\s*false\b", top_body):
            hits.append(m.start())
    return sorted(set(hits))


def _is_robots_meta_noindex(text: str) -> bool:
    """Detect `robots: { ..., index: false }` including nested keys like `googleBot: { ... }`."""
    clean = _strip_js_comments(text)
    for m in re.finditer(r"\brobots\s*:\s*\{", clean):
        top_body = strip_nested_braces(extract_brace_block(clean, m.end() - 1))
        if re.search(r"\bindex\s*:\s*false\b", top_body):
            return True
    return False


def _is_broad_root_header_source(src_pat: str) -> bool:
    """Match Next.js/hosting root header paths (including chained negative-lookahead /((?!_next)(?!img).*)) while skipping public/admin exclusions."""
    if src_pat in ("/", "/*", "/(.*)", "/:path*", "/:path(.*)") or src_pat.startswith(("/(.*)", "/:path*", "/:path(.*)", "/*")):
        return True
    m_neg = re.match(r"^/(?:\:path)?\(((?:\(\?![^)]+\))+).*?\)\*?\$?$", src_pat)
    if m_neg:
        excl = m_neg.group(1).lower()
        if any(pub in excl for pub in ("marketing", "blog", "docs", "shop", "products", "pricing")):
            return False
        return True
    return False


def _env_guard_polarity(clean_text: str, pos: int) -> str:
    """Classify surrounding deployment environment conditionals as preview, production, uncertain, or unconditional."""
    prefix = clean_text[max(0, pos - 480):pos]
    env_pat = (
        r"\b(?:VERCEL_ENV|NODE_ENV|ENVIRONMENT|CONTEXT|CF_PAGES_BRANCH|APP_ENV|IS_PROD|isProd|isProduction|isPreview)\b"
        r"|process\.env\.[A-Z0-9_]*(?:ENV|PROD|PREVIEW|NOINDEX|INDEX|STAGE|STAGING|MODE)"
        r"|hostname\.(?:includes|endsWith|startsWith)"
    )
    if not re.search(env_pat, prefix):
        return "unconditional"

    stmt_tail = re.split(r";|\breturn\b|=>", prefix)[-1]
    if re.search(env_pat, stmt_tail) and "?" in stmt_tail:
        m_env = list(re.finditer(env_pat, stmt_tail))[-1]
        q_idx = stmt_tail.find("?", m_env.start())
        if q_idx != -1:
            cond_part = stmt_tail[:q_idx]
            after_q = stmt_tail[q_idx + 1:]
            in_else = ":" in after_q
            is_prev_cond = bool(re.search(
                r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*!==?\s*['\"]production['\"]|"
                r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*===?\s*['\"](?:preview|staging|development|deploy-preview|branch-deploy)['\"]|"
                r"!\s*(?:IS_PROD|isProd|isProduction)\b|\bisPreview\b|"
                r"hostname\.(?:includes|endsWith|startsWith)\(['\"](?:preview|staging|vercel\.app|netlify\.app|dev\.)",
                cond_part,
            ))
            is_prod_cond = (not is_prev_cond) and bool(re.search(
                r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*===?\s*['\"]production['\"]|"
                r"\b(?:IS_PROD|isProd|isProduction)\b",
                cond_part,
            ))
            if is_prev_cond and not re.search(r"\|\||&&", cond_part):
                return "production" if in_else else "preview"
            if is_prod_cond and not re.search(r"\|\||&&", cond_part):
                return "preview" if in_else else "production"
            return "uncertain"

    if_matches = list(re.finditer(r"\bif\s*\(", prefix))
    if if_matches:
        enclosing_if_conds: List[str] = []
        early_return_prev = False
        early_return_prod = False
        for im in if_matches:
            depth_p = 1
            idx = im.end()
            in_q: Optional[str] = None
            while idx < len(prefix) and depth_p > 0:
                ch = prefix[idx]
                if in_q:
                    if ch == in_q and prefix[idx - 1] != "\\":
                        in_q = None
                else:
                    if ch in ("'", '"', "`"):
                        in_q = ch
                    elif ch == "(":
                        depth_p += 1
                    elif ch == ")":
                        depth_p -= 1
                idx += 1
            if depth_p != 0:
                continue
            cond = prefix[im.end():idx - 1].strip()
            if not re.search(env_pat, cond):
                continue
            is_prev_c = bool(re.search(
                r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*!==?\s*['\"]production['\"]|"
                r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*===?\s*['\"](?:preview|staging|development|deploy-preview|branch-deploy)['\"]|"
                r"!\s*(?:IS_PROD|isProd|isProduction)\b|\bisPreview\b|"
                r"hostname\.(?:includes|endsWith|startsWith)\(['\"](?:preview|staging|vercel\.app|netlify\.app|dev\.)",
                cond,
            ))
            is_prod_c = (not is_prev_c) and bool(re.search(
                r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*===?\s*['\"]production['\"]|"
                r"^(?:\s*(?:IS_PROD|isProd|isProduction)\s*)$",
                cond,
            ))
            has_compound = bool(re.search(r"\|\||&&", cond))
            rest = prefix[idx:].lstrip()
            if rest.startswith("{"):
                b_depth = 0
                b_in_q: Optional[str] = None
                closed_at: Optional[int] = None
                for bi, bch in enumerate(rest):
                    if b_in_q:
                        if bch == b_in_q and rest[bi - 1] != "\\":
                            b_in_q = None
                    else:
                        if bch in ("'", '"', "`"):
                            b_in_q = bch
                        elif bch == "{":
                            b_depth += 1
                        elif bch == "}":
                            b_depth -= 1
                            if b_depth == 0:
                                closed_at = bi
                                break
                if closed_at is None:
                    enclosing_if_conds.append(cond)
                else:
                    body = rest[:closed_at + 1]
                    after_body = rest[closed_at + 1:].lstrip()
                    in_else_block = False
                    if after_body.startswith("else"):
                        else_tail = after_body[4:].lstrip()
                        if else_tail.startswith("{"):
                            ed = 0
                            eq: Optional[str] = None
                            eclosed = False
                            for ei, ech in enumerate(else_tail):
                                if eq:
                                    if ech == eq and else_tail[ei - 1] != "\\":
                                        eq = None
                                else:
                                    if ech in ("'", '"', "`"):
                                        eq = ech
                                    elif ech == "{":
                                        ed += 1
                                    elif ech == "}":
                                        ed -= 1
                                        if ed == 0:
                                            eclosed = True
                                            break
                            if not eclosed:
                                in_else_block = True
                        elif not re.search(r"[;\n]", else_tail):
                            in_else_block = True
                    if in_else_block:
                        if not has_compound and is_prod_c:
                            return "preview"
                        if not has_compound and is_prev_c:
                            return "production"
                        return "uncertain"
                    if re.search(r"\breturn\b", body) and not has_compound:
                        if is_prod_c:
                            early_return_prev = True
                        elif is_prev_c:
                            early_return_prod = True
            else:
                m_stmt_end = re.search(r"[;\n]", rest)
                if m_stmt_end is None:
                    enclosing_if_conds.append(cond)
                else:
                    stmt_txt = rest[:m_stmt_end.start()]
                    after_stmt = rest[m_stmt_end.end():].lstrip()
                    if after_stmt.startswith("else") and not re.search(r"[;\n]", after_stmt[4:].lstrip()):
                        if not has_compound and is_prod_c:
                            return "preview"
                        if not has_compound and is_prev_c:
                            return "production"
                        return "uncertain"
                    if re.search(r"\breturn\b", stmt_txt) and not has_compound:
                        if is_prod_c:
                            early_return_prev = True
                        elif is_prev_c:
                            early_return_prod = True

        if enclosing_if_conds:
            ic = enclosing_if_conds[-1]
            if not re.search(r"\|\||&&", ic):
                if re.search(
                    r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*!==?\s*['\"]production['\"]|"
                    r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*===?\s*['\"](?:preview|staging|development|deploy-preview|branch-deploy)['\"]|"
                    r"!\s*(?:IS_PROD|isProd|isProduction)\b|\bisPreview\b|"
                    r"hostname\.(?:includes|endsWith|startsWith)\(['\"](?:preview|staging|vercel\.app|netlify\.app|dev\.)",
                    ic,
                ):
                    return "preview"
                if re.search(
                    r"(?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*===?\s*['\"]production['\"]|"
                    r"^(?:IS_PROD|isProd|isProduction)$",
                    ic,
                ):
                    return "production"
            return "uncertain"
        if early_return_prev and not early_return_prod:
            return "preview"
        if early_return_prod and not early_return_prev:
            return "production"
    return "uncertain"


def _detect_authoritative_root_noindex(
    repo: Repo,
    base: str,
    files: List[str],
    meta_files: List[str],
    html: List[str],
    route_page_files: Optional[List[str]] = None,
) -> Optional[Tuple[str, str, str]]:
    """Detect authoritative app-wide noindex via X-Robots-Tag headers or root metadata shells."""
    header_cfgs = [
        f for f in files
        if re.search(
            r"(?:^|/)(?:next|nuxt|astro|svelte|remix)\.config\.\w+$|"
            r"(?:^|/)(?:vercel\.json|netlify\.toml|firebase\.json|middleware\.(?:t|j)s|_headers|Caddyfile|nginx[^/]*\.conf)$",
            f,
        )
        and not is_test_path(f) and not is_fixture_path(f)
    ]
    priv_scope_rx = r"/(?:admin|dashboard|app|internal|preview)\b"
    uncertain_hit: Optional[Tuple[str, str, str]] = None
    for f in header_cfgs:
        raw_t = repo.read(f) or ""
        t = _strip_js_comments(raw_t) if f.endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")) else raw_t
        if not (re.search(r"X-Robots-Tag", t, re.I) and re.search(r"\bnoindex\b", t, re.I)):
            continue
        if f.endswith("_headers") or f.endswith("/_headers"):
            cur_path = ""
            for raw_ln in t.splitlines():
                stripped = raw_ln.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if not raw_ln[0].isspace():
                    cur_path = stripped.split()[0]
                elif cur_path in ("/*", "/") and re.search(r"X-Robots-Tag\s*:[^\n]*\bnoindex\b", stripped, re.I):
                    return (f, "strong", f"global X-Robots-Tag: noindex in _headers ({cur_path})")
            continue
        if f.endswith("netlify.toml"):
            for stanza in re.split(r"^\[\[headers\]\]", t, flags=re.M)[1:]:
                if re.search(r"""for\s*=\s*['"]/(?:\*)?['"]""", stanza) and re.search(r"X-Robots-Tag", stanza, re.I) and re.search(r"\bnoindex\b", stanza, re.I):
                    return (f, "strong", "global X-Robots-Tag: noindex in netlify.toml")
            continue
        if "middleware." in f:
            has_path_guard = bool(re.search(rf"pathname\.(?:startsWith|match|includes)\(['\"`]{priv_scope_rx}", t))
            m_cfg = re.search(r"matcher\s*:\s*(\[[^\]]*\]|['\"][^'\"]+['\"])", t, re.S)
            matcher_covers_root = True
            if m_cfg:
                paths_m = re.findall(r"['\"]([^'\"]+)['\"]", m_cfg.group(1))
                if paths_m:
                    matcher_covers_root = any(_is_broad_root_header_source(mp) for mp in paths_m)
            if not has_path_guard and matcher_covers_root:
                for m_x in re.finditer(r"X-Robots-Tag[^\n]*noindex|noindex[^\n]*X-Robots-Tag", t, re.I):
                    pol = _env_guard_polarity(t, m_x.start())
                    if pol == "preview":
                        continue
                    if pol == "uncertain":
                        uncertain_hit = uncertain_hit or (f, "weak", "middleware sets X-Robots-Tag: noindex under environment conditional")
                        continue
                    return (f, "strong", "middleware sets X-Robots-Tag: noindex")
            continue
        if re.search(r"""['"]?(?:source|src)['"]?\s*:""", t):
            for sm in re.finditer(r"""['"]?(?:source|src)['"]?\s*:\s*(['"`])([^'"`]+)\1""", t):
                src_pat = sm.group(2).strip()
                if not _is_broad_root_header_source(src_pat):
                    continue
                rule_blk = _enclosing_rule_block(t, sm.start())
                if rule_blk and re.search(r"X-Robots-Tag", rule_blk, re.I) and re.search(r"\bnoindex\b", rule_blk, re.I):
                    pol = _env_guard_polarity(t, sm.start())
                    if pol == "preview":
                        continue
                    if pol == "uncertain":
                        uncertain_hit = uncertain_hit or (f, "weak", f"X-Robots-Tag: noindex in {f} under environment conditional ({src_pat})")
                        continue
                    return (f, "strong", f"global X-Robots-Tag: noindex in header rule ({src_pat})")
            continue
        if not re.search(priv_scope_rx, t):
            return (f, "strong", "headers config sets X-Robots-Tag: noindex")

    root_layout_re = re.compile(
        r"(?:^|/)(?:src/)?(?:app/(?:\[(?:locale|lang)\]/)?(?:layout|_document|_app)|pages/(?:_document|_app))\.(?:t|j)sx?$"
    )
    root_shells = [f for f in meta_files if root_layout_re.search(f)]
    if not root_shells:
        root_shells = [
            f for f in meta_files
            if re.search(r"(?:^|/)(?:src/)?(?:layouts/default\.(?:t|j)sx?|routes/\+layout\.svelte)$", f)
        ]
    html_roots = [f for f in html[:20] if Path(f).name.lower() == "index.html" or len(html) == 1]
    for f in root_shells + html_roots:
        raw_s = repo.read(f) or ""
        t = _strip_html_comments(raw_s) if f.endswith((".html", ".htm")) else _strip_js_comments(raw_s)
        for pos in _find_robots_noindex_matches(t):
            pol = "unconditional" if f.endswith((".html", ".htm")) else _env_guard_polarity(t, pos)
            if pol == "preview":
                continue
            if pol == "uncertain":
                uncertain_hit = uncertain_hit or (f, "weak", "root metadata sets robots noindex under environment conditional")
                continue
            return (f, "strong", "root metadata sets robots noindex")
    # Route-group or nested layouts only suppress the entire unit when every page route sits under them.
    if route_page_files:
        ni_hits = _noindex_layout_hits(repo, meta_files)
        if ni_hits:
            ni_prefixes = tuple(p for _, p in ni_hits)
            if all(rp.startswith(ni_prefixes) for rp in route_page_files):
                return (ni_hits[0][0], "strong", "all route pages are scoped under noindex layout")
    return uncertain_hit


_NESTED_LAYOUT_RE = re.compile(
    r"(?:^|/)(?:src/)?(?:app/.+/layout\.(?:t|j)sx?|routes/.+/\+layout\.svelte)$"
)


def _noindex_layout_hits(repo: Repo, meta_files: List[str]) -> List[Tuple[str, str]]:
    """Return (layout_file, dir_prefix) for nested/route-group layouts setting non-preview robots noindex."""
    hits: List[Tuple[str, str]] = []
    for f in meta_files:
        if not _NESTED_LAYOUT_RE.search(f):
            continue
        t = _strip_js_comments(repo.read(f) or "")
        for pos in _find_robots_noindex_matches(t):
            pol = _env_guard_polarity(t, pos)
            if pol in ("unconditional", "production"):
                pfx = os.path.dirname(f).replace("\\", "/").rstrip("/") + "/"
                hits.append((f, pfx))
                break
    return hits


def noindex_layout_prefixes(repo: Repo, meta_files: List[str]) -> List[str]:
    """Return directory prefixes for nested/route-group layouts setting non-preview robots noindex."""
    return sorted({pfx for _, pfx in _noindex_layout_hits(repo, meta_files)})


def _detect_robots_disallow_all(repo: Repo, seo_files: List[str]) -> Optional[Tuple[str, str, str]]:
    """Detect unconditional Disallow: / in robots.txt / robots.ts when no positive SEO surface exists."""
    for f in seo_files:
        t = (repo.read(f) or "").lstrip("\ufeff")
        if f.endswith("robots.txt") and re.search(r"^disallow:\s*/\s*$", t, re.I | re.M):
            return (f, "strong", "robots rules disallow root path (/)")
        if re.search(r"robots(?:\.txt)?\.(?:t|j)s$", f):
            t_clean = _strip_js_comments(t)
            for m_dis in re.finditer(r"disallow\s*:\s*(?:\[[^\]]*['\"]/\s*['\"][^\]]*\]|['\"]/\s*['\"])", t_clean, re.I):
                pol = _env_guard_polarity(t_clean, m_dis.start())
                if pol == "preview":
                    continue
                if pol == "uncertain":
                    return (f, "weak", "robots generator disallows / under environment conditional")
                return (f, "strong", "robots rules disallow root path (/)")
    return None


def _robots_file_disallows_all(repo: Repo, path: str) -> bool:
    t = (repo.read(path) or "").lstrip("\ufeff")
    if path.endswith("robots.txt"):
        return bool(re.search(r"^disallow:\s*/\s*$", t, re.I | re.M))
    if re.search(r"robots(?:\.txt)?\.(?:t|j)s$", path):
        t_clean = _strip_js_comments(t)
        for m_dis in re.finditer(r"disallow\s*:\s*(?:\[[^\]]*['\"]/\s*['\"][^\]]*\]|['\"]/\s*['\"])", t_clean, re.I):
            if _env_guard_polarity(t_clean, m_dis.start()) in ("unconditional", "production"):
                return True
        return False
    return False


def _route_subpath(path: str) -> str:
    return re.sub(r"^(?:.*?/)?(?:src/)?(?:app|pages|routes)/", "", path)


def _seo_profile(
    repo: Repo,
    files: List[str],
    techs: Dict[str, List[Dict]],
    sig: SignalSet,
    seo_files: List[str],
    meta_files: List[str],
    html: List[str],
    route_files: List[str],
    unit_role: str = "unclassified",
    public_seo_eligible: bool = False,
    ni_layout_prefixes: Optional[List[str]] = None,
) -> Dict:
    """Summarize public vs private route boundaries, rendering mode, and authoritative SEO eligibility."""
    private_seg = re.compile(r"(?:^|/)(?:admin|dashboard|app|account|settings|billing|auth|login|signin|sign-in|signup|sign-up|portal|internal)(?:/|$)", re.I)
    ni_tup = tuple(ni_layout_prefixes or ())
    public_routes = [f for f in route_files if not private_seg.search(_route_subpath(f)) and not (ni_tup and f.startswith(ni_tup))]
    private_routes = [f for f in route_files if private_seg.search(_route_subpath(f)) or (ni_tup and f.startswith(ni_tup))]

    if unit_role in ("private_noindex", "private_csr_app"):
        archetype = "private_app"
    elif unit_role == "shared_package":
        archetype = "shared_package"
    elif unit_role == "ambiguous":
        archetype = "unclassified"
    elif unit_role == "docs_site":
        archetype = "public_content"
    elif sig.strength("hybrid_saas") == "strong":
        archetype = "hybrid_saas"
    elif sig.strength("ecommerce") == "strong":
        archetype = "ecommerce"
    elif sig.strength("local_business") == "strong":
        archetype = "local_business"
    elif sig.strength("content_site") == "strong" or unit_role == "static_html":
        archetype = "public_content"
    elif sig.strength("csr_spa") == "strong":
        archetype = "csr_spa"
    else:
        archetype = "unclassified"

    if sig.strength("ssr_ssg") == "strong":
        rendering = "ssr_ssg"
    elif (
        sig.strength("csr_spa") == "strong"
        or unit_role == "private_csr_app"
        or (sig.strength("spa") == "strong" and html and sig.strength("http_server") != "strong")
        or (
            html
            and sig.strength("http_server") != "strong"
            and any(t["name"] == "vite" and t["strength"] == "strong" for t in techs.get("build_tool", []))
            and any(t["strength"] in ("strong", "weak") and not t.get("non_prod_only") for t in techs.get("frontend_framework", []))
        )
    ):
        rendering = "csr_spa"
    elif html and (unit_role == "static_html" or public_seo_eligible):
        rendering = "static_html"
    elif html and sig.strength("http_server") != "strong":
        rendering = "static_html"
    else:
        rendering = "unknown"

    prof = {
        "unit_role": unit_role,
        "public_seo_eligible": public_seo_eligible,
        "archetype": archetype,
        "rendering_mode": rendering,
        "public_route_templates": len(public_routes),
        "private_route_templates": len(private_routes),
        "seo_artifacts": seo_files[:10],
        "metadata_templates": len(meta_files),
    }
    if ni_layout_prefixes:
        prof["noindex_layout_prefixes"] = sorted(ni_layout_prefixes)
    return prof


def _discover_unit(repo: Repo, unit: str, units: List[str]) -> Dict:
    files = _files_for_unit(repo, unit, units)
    base = "" if unit == "." else unit + "/"
    manifests = [f for f in files if "/" not in f[len(base):] and (Path(f).name in MANIFESTS or Path(f).suffix == ".csproj"
                 or (Path(f).name.startswith("requirements") and f.endswith(".txt")))]
    deps: Dict[str, Dict] = {}
    for m in manifests:
        m_deps, m_sections = parse_manifest_provenance(repo, m)
        for name, ver in m_deps.items():
            secs = set(m_sections.get(name) or ())
            if name not in deps:
                deps[name] = {"version": ver, "manifest": m, "sections": secs}
            else:
                deps[name]["sections"].update(secs)
    lockfiles = [f for f in files if Path(f).name in LOCKFILES and "/" not in f[len(base):]]
    if unit == ".":
        lockfiles += [f for f in repo.files if Path(f).name in LOCKFILES and "/" not in f]
    source_set = set(repo.source_files(base.rstrip("/") or ""))
    sources = [f for f in files if f in source_set and not is_doc_path(f[len(base):])]
    tests = [f for f in files if is_test_path(f) and os.path.splitext(f)[1] in {".js", ".ts", ".tsx", ".jsx", ".py", ".go", ".rb", ".java", ".kt", ".rs", ".dart", ".mjs", ".cjs"}]
    imports = _imports(repo, sources)
    langs = Counter(LANG_BY_EXT[os.path.splitext(f)[1].lower()] for f in files if os.path.splitext(f)[1].lower() in LANG_BY_EXT)

    ui_files = [f for f in sources if os.path.splitext(f)[1] in (".jsx", ".tsx", ".vue", ".svelte", ".astro")]
    framework_cfg = [
        f for f in files
        if not is_test_path(f) and not is_fixture_path(f) and not is_doc_path(f[len(base):])
        and re.search(r"(?:^|/)(?:next|nuxt|astro|svelte|vite|gatsby|remix|vue)\.config\.\w+$|(?:^|/)gatsby-config\.\w+$", f)
    ]
    _fw_cfg_patterns = {
        "next": r"(?:^|/)next\.config\.\w+$",
        "nuxt": r"(?:^|/)nuxt\.config\.\w+$",
        "nuxt3": r"(?:^|/)nuxt\.config\.\w+$",
        "astro": r"(?:^|/)astro\.config\.\w+$",
        "@sveltejs/kit": r"(?:^|/)svelte\.config\.\w+$",
        "svelte": r"(?:^|/)svelte\.config\.\w+$",
        "vite": r"(?:^|/)vite\.config\.\w+$",
        "gatsby": r"(?:^|/)gatsby-config\.\w+$|(?:^|/)gatsby\.config\.\w+$",
        "@remix-run/react": r"(?:^|/)remix\.config\.\w+$",
        "@remix-run/node": r"(?:^|/)remix\.config\.\w+$",
        "remix": r"(?:^|/)remix\.config\.\w+$",
        "vue": r"(?:^|/)vue\.config\.\w+$",
    }
    _fw_route_patterns = {
        "next": r"^(?:src/)?(?:app/(?:.+/)?(?:page|layout|route|loading|error|not-found)|pages/(?:_app|_document|_error|api/.+))\.(?:t|j)sx?$",
        "nuxt": r"^(?:pages|server/api)/.+\.(?:vue|t|j)s$",
        "nuxt3": r"^(?:pages|server/api)/.+\.(?:vue|t|j)s$",
        "astro": r"^(?:src/)?pages/.+\.astro$",
        "@sveltejs/kit": r"^(?:src/)?routes/.+\.(?:svelte|t|j)s$",
        "@remix-run/react": r"^app/routes/.+\.(?:t|j)sx?$",
        "remix": r"^app/routes/.+\.(?:t|j)sx?$",
    }
    _fw_specific_route_patterns = {
        "next": r"^(?:src/)?pages/(?:_app|_document|_error)\.(?:t|j)sx?$",
    }
    sig = SignalSet()
    techs: Dict[str, List[Dict]] = defaultdict(list)
    vitepress_cfgs = [
        f for f in files
        if not is_test_path(f)
        and not is_fixture_path(f)
        and re.search(r"^(?:docs/)?\.vitepress/config\.(?:t|j|mt|mj)s$", f[len(base):])
    ]
    has_competing_app_shell = (
        bool(framework_cfg)
        or any(
            k in deps and k not in ("vitepress", "vue")
            for k in TECH
            if TECH[k][0] in ("backend_framework", "fullstack_framework", "frontend_framework", "ssg")
        )
        or any(
            f.endswith("index.html") and not is_doc_path(f[len(base):])
            for f in files
            if not is_test_path(f) and not is_fixture_path(f)
        )
    )
    is_standalone_vitepress = (
        "vitepress" in deps
        and bool(vitepress_cfgs)
        and (
            any(not f[len(base):].startswith("docs/") for f in vitepress_cfgs)
            or not has_competing_app_shell
        )
    )
    has_non_api_next_surface = bool(ui_files) or any(
        not is_test_path(f)
        and not is_fixture_path(f)
        and not is_doc_path(f[len(base):])
        and re.search(
            r"^(?:src/)?(?:app/(?:.+/)?(?:page|layout|loading|error|not-found)|pages/(?!api/).+)\.(?:t|j)sx?$|\.html?$",
            f[len(base):],
        )
        for f in files
    )
    for name, meta in deps.items():
        key = name if name in TECH else name.lower()
        if key not in TECH:
            continue
        category, label, pymod = TECH[key]
        secs = set(meta.get("sections") or ())
        in_prod = "dependencies" in secs
        in_dev = "devDependencies" in secs
        in_opt = "optionalDependencies" in secs
        in_peer = "peerDependencies" in secs
        non_prod_only = bool(secs) and not in_prod
        is_peer_only = in_peer and not (in_prod or in_dev or in_opt)
        is_dev_only = in_dev and not (in_prod or in_opt or in_peer)
        is_opt_only = in_opt and not (in_prod or in_dev or in_peer)
        fw_pat = _fw_cfg_patterns.get(key)
        matching_cfg = [
            f for f in framework_cfg
            if fw_pat and re.search(fw_pat, f) and "/" not in f[len(base):]
        ] if fw_pat else []
        route_pat = _fw_route_patterns.get(key)
        matching_routes = [
            f for f in files
            if route_pat
            and not is_test_path(f)
            and not is_fixture_path(f)
            and not is_doc_path(f[len(base):])
            and re.search(route_pat, f[len(base):])
        ] if route_pat else []
        spec_route_pat = _fw_specific_route_patterns.get(key)
        matching_specific_routes = [
            f for f in files
            if spec_route_pat
            and not is_test_path(f)
            and not is_fixture_path(f)
            and not is_doc_path(f[len(base):])
            and re.search(spec_route_pat, f[len(base):])
        ] if spec_route_pat else []
        used_at = imports.get(pymod or name) or imports.get(name) or imports.get(name.replace("-", "_"))
        if category in ("frontend_framework", "fullstack_framework", "ssg"):
            if is_peer_only:
                used_at = used_at or ([(matching_cfg[0], 1)] if matching_cfg else None)
            elif key == "vitepress" and is_standalone_vitepress:
                used_at = used_at or [(vitepress_cfgs[0], 1)]
            elif non_prod_only:
                # For non-production-only declarations (dev/optional/peer combinations),
                # require credible framework-specific evidence (imports, unit-root config,
                # or framework-unique entrypoints). Generic app/page/layout/api filenames
                # alone are insufficient for Next.js.
                if key == "next":
                    used_at = used_at or ([(matching_cfg[0], 1)] if matching_cfg else ([(matching_specific_routes[0], 1)] if matching_specific_routes else None))
                else:
                    used_at = used_at or ([(matching_cfg[0], 1)] if matching_cfg else ([(matching_routes[0], 1)] if matching_routes else None))
            elif key == "next":
                if ui_files or matching_cfg or matching_routes:
                    used_at = used_at or [((ui_files or matching_cfg or matching_routes)[0], 1)]
            elif ui_files or matching_cfg:
                used_at = used_at or [((ui_files or matching_cfg)[0], 1)]  # JSX transform / file-system routing need no import
        if name == "flutter" or category in ("testing", "e2e", "lint", "format", "types", "build_tool", "orm_tooling",
                                               "migrations_tool", "llm_eval", "mutation_testing", "load_testing", "a11y_testing"):
            used_at = used_at or [(meta["manifest"], 1)]  # tooling is "used" by being configured
        if is_peer_only and not matching_cfg:
            strength = "weak"
            ev_note = f"{label} ({name} {meta['version']}) declared in peerDependencies (compatible, not an application runtime)"
        elif non_prod_only and category in ("frontend_framework", "fullstack_framework", "ssg") and not used_at:
            strength = "weak"
            sec_label = ", ".join(sorted(secs))
            ev_note = f"{label} ({name} {meta['version']}) declared in non-production section(s) ({sec_label}) without framework app evidence"
        else:
            strength = "strong" if used_at else "weak"
            ev_note = f"{label} ({name} {meta['version']}) " + ("imported/used" if used_at else "declared, no import found")
        ev = evidence("file", f"{used_at[0][0]}:{used_at[0][1]}" if used_at else f"{meta['manifest']}:1",
                      note=ev_note,
                      source="discover")
        api_only_next = (
            key == "next"
            and strength == "strong"
            and not non_prod_only
            and not has_non_api_next_surface
            and bool(matching_routes)
        )
        tech_item = {"name": name, "label": label, "version": meta["version"], "strength": strength,
                     "evidence": ev["ref"]}
        if secs:
            tech_item["provenance"] = sorted(secs)
        if non_prod_only:
            tech_item["non_prod_only"] = True
        if is_peer_only:
            tech_item["peer_only"] = True
        if is_dev_only:
            tech_item["dev_only"] = True
        if is_opt_only:
            tech_item["optional_only"] = True
        if api_only_next:
            tech_item["api_only"] = True
        techs[category].append(tech_item)
        native_only = name in ("react", "react-dom") and "react-native" in deps and "react-dom" not in deps
        for s in CATEGORY_SIGNALS.get(category, []):
            if native_only and s == "frontend_web":
                continue
            if api_only_next and s == "frontend_web":
                continue
            sig.add(s, strength, ev)
        if category in ("frontend_framework", "fullstack_framework") and not native_only and not api_only_next and name not in ("react-dom",):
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
    has_weak_only_next = any(
        t["name"] == "next" and t["strength"] == "weak" and t.get("non_prod_only")
        for t in techs.get("fullstack_framework", [])
    )
    has_strong_fw_server = any(
        t["strength"] == "strong"
        for cat in ("backend_framework", "fullstack_framework")
        for t in techs.get(cat, [])
    )
    # file-structure signals
    for f in files:
        rel_f = f[len(base):]
        non_app = is_test_path(f) or is_fixture_path(f) or is_doc_path(rel_f)
        if not non_app and re.search(r"(^|/)(app|src/app)/.*route\.(t|j)sx?$|(^|/)pages/api/", rel_f):
            if has_strong_fw_server or not has_weak_only_next:
                sig.add("http_server", "strong", evidence("file", f + ":1", note="framework route handler file", source="discover"))
        if not non_app and f.endswith(("index.html",)) and "/" not in rel_f.replace("public/", "").replace("src/", ""):
            sig.add("frontend_web", "strong", evidence("file", f + ":1", note="HTML entry point", source="discover"))
        if not non_app and Path(f).suffix in (".jsx", ".tsx", ".vue", ".svelte", ".astro") and "react-native" not in deps:
            sig.add("frontend_web", "strong", evidence("file", f + ":1", note="UI component file", source="discover"))
        if not non_app and (MIGRATION_PATH_RE.search(f) or (re.search(r"/migrations/\d{4}_[^/]+\.py$", f))):
            sig.add("migrations", "strong", evidence("file", f + ":1", note="migration file", source="discover"))
            sig.add("database", "strong", evidence("file", f + ":1", note="migration file", source="discover"))
        if not non_app and f.endswith("schema.prisma"):
            sig.add("database", "strong", evidence("file", f + ":1", note="Prisma schema", source="discover"))
            if re.search(r'provider\s*=\s*"postgres(ql)?"', repo.read(f) or ""):
                sig.add("postgres", "strong", evidence("file", f + ":1", note="Prisma postgres provider", source="discover"))
        if not non_app and (Path(f).name in ("AndroidManifest.xml", "Info.plist", "pubspec.yaml") or f.endswith(".xcodeproj/project.pbxproj")):
            sig.add("mobile", "strong", evidence("file", f + ":1", note="mobile platform file", source="discover"))
        if not non_app and (Path(f).name in ("dbt_project.yml",) or re.search(r"(^|/)dags/[^/]+\.py$", f)):
            sig.add("data_pipeline", "strong", evidence("file", f + ":1", note="data pipeline definition", source="discover"))
        if not non_app and re.search(r"(^|/)(content|posts|blog)/.+\.mdx?$", f):
            sig.add("content_site", "strong", evidence("file", f + ":1", note="content file", source="discover"))
        if not non_app and Path(f).suffix == ".ipynb":
            sig.add("ml", "weak", evidence("file", f + ":1", note="notebook", source="discover"))
    for name in deps:
        if name in ("pg", "postgres", "psycopg2", "psycopg2-binary", "psycopg", "asyncpg", "github.com/jackc/pgx/v5", "@neondatabase/serverless"):
            sig.add("postgres", "strong" if sig.strength("database") == "strong" else "weak",
                    evidence("file", deps[name]["manifest"] + ":1", note=f"Postgres driver {name}", source="discover"))
    # schema-derived signals
    schema_files = [
        f for f in files
        if SCHEMA_FILE_RE.search(f)
        and not is_test_path(f)
        and not is_fixture_path(f)
        and not is_doc_path(f[len(base):])
    ]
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
    # Public, indexable pages vs intentional noindex apps: exclude standalone documentation/coverage HTML files.
    html = [
        f for f in files
        if f.endswith((".html", ".htm"))
        and not is_test_path(f) and not is_fixture_path(f)
        and not is_generated_or_doc_html(f)
    ]
    has_docs_vitepress_root = (
        is_standalone_vitepress
        and any(t["name"] == "vitepress" and t["strength"] == "strong" for t in techs.get("ssg", []))
        and any(f[len(base):].startswith("docs/") for f in vitepress_cfgs)
    )
    seo_files = [
        f for f in files
        if re.search(
            r"(?:^|/)(?:public/|static/)?(?:robots\.txt|sitemap[^/]*\.xml)$|"
            r"(?:^|/)(?:src/)?app/(?:robots|sitemap)\.(?:t|j)s$|"
            r"robots\.txt\.(?:t|j)s$|next-sitemap\.config",
            f,
        )
        and not is_test_path(f) and not is_fixture_path(f)
        and (not is_doc_path(f[len(base):]) or (has_docs_vitepress_root and f[len(base):].startswith("docs/public/")))
    ]
    meta_files = [
        f for f in files
        if re.search(
            r"(?:^|/)(?:src/)?app/(?:.+/)?(?:layout|page)\.(?:t|j)sx?$|"
            r"(?:^|/)(?:src/)?pages/(?!api/).+\.(?:t|j)sx?$|"
            r"(?:^|/)(?:src/)?(?:routes|pages)/.*\.(?:astro|svelte|vue)$",
            f,
        )
        and not re.search(r"(?:^|/)pages/api/|/api/", f)
        and not is_test_path(f) and not is_fixture_path(f) and not is_doc_path(f[len(base):])
    ]
    route_page_files = [
        f for f in meta_files
        if not re.search(r"(?:^|/)(?:_document|_app|_error|layout)\.(?:t|j)sx?$|\+layout\.svelte$", f)
        and not is_error_template(f)
    ] + [f for f in html if not is_error_html_page(f)]

    # Identify shared library packages early so unimported packages do not emit standalone SEO signals
    ssr_frameworks = {"next", "nuxt", "astro", "@remix-run/react", "@sveltejs/kit", "gatsby", "@tanstack/react-start", "@docusaurus/core", "vitepress", "@11ty/eleventy"}
    docs_frameworks = {"@docusaurus/core", "vitepress", "mkdocs"}
    has_ssr = any(
        t["name"] in ssr_frameworks and t["strength"] == "strong" and not t.get("api_only")
        for ts in techs.values() for t in ts
    )
    has_docs_fw = any(t["name"] in docs_frameworks and t["strength"] == "strong" for ts in techs.values() for t in ts)
    is_shared_pkg = (
        unit != "."
        and not meta_files
        and not html
        and not seo_files
        and not has_ssr
        and sig.strength("http_server") != "strong"
        and (
            sig.strength("library") is not None
            or bool(ui_files)
            or bool(re.match(r"^(?:packages|libs|shared)(?:/|$)", unit))
        )
    )

    if not is_shared_pkg:
        if has_ssr:
            first_ssr = next(t for ts in techs.values() for t in ts if t["name"] in ssr_frameworks and t["strength"] == "strong")
            sig.add("ssr_ssg", "strong", evidence("file", first_ssr["evidence"], note=f"SSR/SSG framework {first_ssr['label']}", source="discover"))

        for cfg in framework_cfg:
            cfg_text = _strip_js_comments(repo.read(cfg) or "")
            if re.search(r"@nuxtjs/seo|@astrojs/sitemap|@astrojs/rss|nuxt-simple-sitemap", cfg_text):
                sig.add("content_site", "strong", evidence("file", cfg + ":1", note="SEO module configured in framework config", source="discover"))
            m_loc = re.search(r"\blocale[s]?\s*:\s*\[([^\]]*)\]", cfg_text)
            if m_loc:
                loc_items = {x.lower() for x in re.findall(r"['\"]([a-zA-Z]{2,3}(?:[-_][a-zA-Z0-9]{2,4})?)['\"]", m_loc.group(1))}
                if len(loc_items) >= 2:
                    sig.add("i18n_site", "strong", evidence("file", cfg + ":1", note="multilingual locales configured in framework config", source="discover"))
            elif re.search(r"\bi18n\s*:", cfg_text) and not re.search(r"\blocales\s*:\s*\[", cfg_text):
                sig.add("i18n_site", "strong", evidence("file", cfg + ":1", note="i18n configured in framework config", source="discover"))
            if re.search(r"@nuxtjs/i18n|nuxt-i18n", cfg_text):
                sig.add("i18n_site", "strong", evidence("file", cfg + ":1", note="Nuxt i18n module configured", source="discover"))

        for f in meta_files + html[:50]:
            if re.search(r"(?:^|/)(?:\[locale\]|\[lang\]|\[\[?\.\.\.locale\]\]?)/", f):
                sig.add("i18n_site", "strong", evidence("file", f + ":1", note="localized route segment", source="discover"))
            if re.search(r"(?:^|/)(?:locations?|stores?|branches?)/", f, re.I):
                sig.add("local_business", "strong", evidence("file", f + ":1", note="store/location route template", source="discover"))
            if re.search(r"(?:^|/)(?:products?|shop|catalog|collections?|store)/", f, re.I) and (sig.strength("payments") == "strong" or techs.get("ecommerce")):
                sig.add("ecommerce", "strong", evidence("file", f + ":1", note="e-commerce catalog route", source="discover"))

        inspect_files = list(dict.fromkeys(meta_files[:40] + ui_files[:40] + html[:50]))
        for f in inspect_files:
            raw_txt = repo.read(f) or ""
            txt = _strip_html_comments(raw_txt) if f.endswith((".html", ".htm")) else _strip_js_comments(raw_txt)
            if re.search(r"application/ld\+json", txt):
                sig.add("structured_data", "strong", evidence("file", f + ":1", note="JSON-LD structured data block", source="discover"))
            if re.search(r"\bhreflang\b|\balternates\s*:\s*\{[^}]*\blanguages\b", txt, re.S):
                sig.add("i18n_site", "strong", evidence("file", f + ":1", note="hreflang / alternates.languages metadata", source="discover"))
            if re.search(r"""['"]LocalBusiness['"]|PostalAddress|OpeningHoursSpecification""", txt):
                sig.add("local_business", "strong", evidence("file", f + ":1", note="LocalBusiness structured data", source="discover"))
            if re.search(r"""['"]Product['"]""", txt) and re.search(r"application/ld\+json|schema\.org", txt):
                sig.add("ecommerce", "strong", evidence("file", f + ":1", note="Product schema markup", source="discover"))
            if re.search(r"""['"]VideoObject['"]|youtube\.com/embed|player\.vimeo\.com|stream\.mux\.com|videodelivery\.net""", txt):
                sig.add("video_content", "strong", evidence("file", f + ":1", note="embedded video or VideoObject markup", source="discover"))
            elif "<video" in txt and not (re.search(r"\bautoPlay\b|\bautoplay\b", txt) and re.search(r"\bmuted\b", txt) and re.search(r"\bloop\b", txt)):
                sig.add("video_content", "strong", evidence("file", f + ":1", note="non-ambient <video> element", source="discover"))

    def _is_positive_seo_meta(text: str) -> bool:
        clean = _strip_js_comments(text)
        non_preview_noindex = any(_env_guard_polarity(clean, pos) != "preview" for pos in _find_robots_noindex_matches(clean))
        if non_preview_noindex:
            return False
        if re.search(r"\b(?:metadataBase|openGraph|alternates|NextSeo|useSeoMeta|useHead|titleTemplate)\b|application/ld\+json", clean):
            return True
        m_rob = re.search(r"\brobots\s*:\s*\{", clean)
        return bool(m_rob and not _find_robots_noindex_matches(clean))

    # 1. Authoritative root-level noindex (global X-Robots-Tag headers or root shell metadata) takes precedence
    # over child-page openGraph/canonical metadata or root metadataBase.
    ni_layout_pfx = [] if is_shared_pkg else noindex_layout_prefixes(repo, meta_files)
    ni_layout_tup = tuple(ni_layout_pfx)
    auth_noindex = None if is_shared_pkg else _detect_authoritative_root_noindex(repo, base, files, meta_files, html, route_page_files=route_page_files)
    has_strong_auth_noindex = bool(auth_noindex and auth_noindex[1] == "strong")

    meta_files_public = [f for f in meta_files if not (ni_layout_tup and f.startswith(ni_layout_tup))]
    has_app_seo_metadata = (not has_strong_auth_noindex) and any(_is_positive_seo_meta(repo.read(f) or "") for f in meta_files_public[:40])
    has_static_meta = (
        not has_strong_auth_noindex
        and any(
            re.search(r"<meta\b[^>]+name\s*=\s*['\"]description['\"]|<link\b[^>]+rel\s*=\s*['\"]canonical['\"]|property\s*=\s*['\"]og:", _strip_html_comments(repo.read(f) or ""), re.I)
            for f in html[:50]
        )
    )
    has_spa_head_seo = any(
        t["name"] in ("react-helmet", "react-helmet-async", "@unhead/vue", "vue-meta")
        and t["strength"] == "strong"
        for ts in techs.values() for t in ts
    ) or any(re.search(r"<Helmet\b|useHead\(|useSeoMeta\(", _strip_js_comments(repo.read(f) or "")) for f in ui_files[:30])
    vitepress_doc_pages = [
        f for f in files
        if has_docs_vitepress_root
        and f[len(base):].startswith("docs/")
        and f.endswith((".md", ".mdx"))
        and not is_test_path(f) and not is_fixture_path(f)
    ]
    non_disallow_seo = [f for f in seo_files if not _robots_file_disallows_all(repo, f)]
    has_explicit_public_seo = bool(non_disallow_seo) or bool(vitepress_doc_pages) or has_app_seo_metadata or (has_static_meta and (not sig.strength("spa") or has_spa_head_seo or any(re.search(r"<meta\s+name=['\"]description", _strip_html_comments(repo.read(f) or "")) for f in html[:20])))

    if is_shared_pkg:
        for k in ("content_site", "noindex_app", "i18n_site", "csr_spa", "ssr_ssg", "ecommerce", "structured_data", "local_business", "video_content", "hybrid_saas"):
            sig.data.pop(k, None)
        unit_role = "shared_package"
        public_seo_eligible = False
    elif has_strong_auth_noindex:
        sig.add("noindex_app", "strong", evidence("file", auth_noindex[0] + ":1", note=auth_noindex[2], source="discover"))
        unit_role = "private_noindex"
        public_seo_eligible = False
    else:
        if auth_noindex:
            sig.add("noindex_app", auth_noindex[1], evidence("file", auth_noindex[0] + ":1", note=auth_noindex[2], source="discover"))
        robots_disallow_ref = None if has_explicit_public_seo else _detect_robots_disallow_all(repo, seo_files)
        if robots_disallow_ref:
            sig.add("noindex_app", robots_disallow_ref[1], evidence("file", robots_disallow_ref[0] + ":1", note=robots_disallow_ref[2], source="discover"))
        if sig.strength("noindex_app") == "strong":
            unit_role = "private_noindex"
            public_seo_eligible = False
        elif has_ssr and has_explicit_public_seo:
            ref_file = (non_disallow_seo or meta_files or html or vitepress_doc_pages)[0]
            sig.add("content_site", "strong", evidence("file", ref_file + ":1", note="SEO artifacts (robots/sitemap/SEO metadata)", source="discover"))
            unit_role = "docs_site" if has_docs_fw else "public_web"
            public_seo_eligible = True
        elif has_ssr:
            private_seg_u = re.compile(r"(?:^|/)(?:admin|dashboard|app|account|settings|billing|auth|login|signin|sign-in|signup|sign-up|portal|internal)(?:/|$)", re.I)
            priv_rt_cnt = sum(1 for rf in route_page_files if private_seg_u.search(_route_subpath(rf)))
            pub_rt_cnt = sum(1 for rf in route_page_files if not private_seg_u.search(_route_subpath(rf)))
            if priv_rt_cnt > 0 and pub_rt_cnt == 0:
                unit_role = "private_csr_app"
            else:
                unit_role = "ambiguous"
                if not sig.strength("noindex_app"):
                    sig.add("content_site", "weak", evidence("discovery", note="SSR/SSG framework: public indexable pages are possible but not confirmed", source="discover"))
            public_seo_eligible = False
        elif sig.strength("spa") == "strong" and html and sig.strength("http_server") != "strong":
            priv_csr_re = re.compile(
                r"(?:^|/)(?:admin|dashboard|crm|portal|workspace|console|backoffice|internal|settings|billing|auth|login)(?:/|\.|[A-Z]|$)"
                r"|<title\b[^>]*>[^<]*\b(?:Dashboard|CRM|Portal|Admin|Console|Workspace)\b"
                r"|<(?:AuthGuard|ProtectedRoute|RequireAuth|LoginForm|SignInForm)\b"
                r"|\b(?:useSession|useAuth|AuthProvider)\b",
                re.I,
            )
            has_priv_csr_cues = any(
                priv_csr_re.search(f) or priv_csr_re.search(repo.read(f) or "")
                for f in (html[:10] + ui_files[:20] + sources[:20])
            )
            if has_explicit_public_seo and not (has_priv_csr_cues and not non_disallow_seo):
                sig.add("csr_spa", "strong", evidence("file", html[0] + ":1", note="Client-side SPA shell without SSR/SSG framework", source="discover"))
                ref_file = (non_disallow_seo or html)[0]
                sig.add("content_site", "strong", evidence("file", ref_file + ":1", note="Public CSR SPA with explicit SEO metadata/artifacts", source="discover"))
                unit_role = "public_web"
                public_seo_eligible = True
            elif has_priv_csr_cues:
                unit_role = "private_csr_app"
                public_seo_eligible = False
            else:
                unit_role = "ambiguous"
                public_seo_eligible = False
        elif html and not sig.strength("http_server"):
            # Genuine static HTML website without HTTP server or JS SPA bundle
            sig.add("content_site", "strong" if has_explicit_public_seo else "weak", evidence("file", html[0] + ":1", note="static HTML pages", source="discover"))
            unit_role = "static_html"
            public_seo_eligible = True
        elif has_explicit_public_seo:
            ref_file = (non_disallow_seo or meta_files or html)[0]
            sig.add("content_site", "strong", evidence("file", ref_file + ":1", note="SEO artifacts (robots/sitemap/SEO metadata)", source="discover"))
            unit_role = "docs_site" if has_docs_fw else "public_web"
            public_seo_eligible = True
        elif sig.strength("content_site") == "strong":
            unit_role = "docs_site" if has_docs_fw else "public_web"
            public_seo_eligible = True
        else:
            unit_role = "unclassified"
            public_seo_eligible = False

    # Hybrid SaaS: strong public content_site combined with authenticated or path-scoped noindex routes in the SAME public unit
    if public_seo_eligible and sig.strength("content_site") == "strong":
        has_priv_routes = any(
            re.search(r"(?:^|/)(?:admin|dashboard|app|account|settings|portal)(?:/|$)", _route_subpath(rf), re.I)
            or (ni_layout_tup and rf.startswith(ni_layout_tup))
            for rf in route_page_files
        )
        has_scoped_noindex = bool(ni_layout_pfx) or any(
            re.search(r"X-Robots-Tag", repo.read(cf) or "", re.I) and re.search(r"/dashboard|/app|/admin|/internal", repo.read(cf) or "", re.I)
            for cf in files if re.search(r"(?:^|/)(?:next|nuxt)\.config\.\w+$|(?:^|/)(?:vercel\.json|middleware\.(?:t|j)s|_headers)$", cf)
        )
        if has_priv_routes or has_scoped_noindex:
            sig.add("hybrid_saas", "strong", evidence("discovery", note="Public content/SEO routes coexist with private/authenticated app routes", source="discover"))

    seo_prof = _seo_profile(repo, files, techs, sig, seo_files, meta_files, html, route_page_files, unit_role=unit_role, public_seo_eligible=public_seo_eligible, ni_layout_prefixes=ni_layout_pfx)
    if has_docs_vitepress_root:
        seo_prof["vitepress_docs_dir"] = True

    return {
        "path": unit, "name": _unit_name(repo, unit, manifests), "manifests": manifests,
        "lockfiles": sorted(set(lockfiles)), "languages": dict(langs.most_common(8)),
        "package_managers": sorted({LOCKFILES[Path(l).name] for l in lockfiles}),
        "technologies": dict(techs), "dependency_count": len(deps), "source_files": len(sources),
        "test_files": len(tests), "signals": sig.data, "commands": _commands(repo, base, manifests, deps),
        "kind": _unit_kind(sig), "seo_profile": seo_prof,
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
            if "apiVersion:" in text and (K8S_KIND_RE.search(text) or K8S_EXTRA_KIND_RE.search(text)):
                sig.add("kubernetes", "strong", evidence("file", f + ":1", note="Kubernetes manifest", source="discover"))
                sig.add("deploy_config", "strong", evidence("file", f + ":1", note="Kubernetes manifest", source="discover"))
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
