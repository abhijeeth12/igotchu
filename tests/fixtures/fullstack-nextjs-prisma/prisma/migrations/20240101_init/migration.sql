CREATE TABLE "Project" ("id" TEXT PRIMARY KEY, "name" TEXT NOT NULL, "budget" DOUBLE PRECISION NOT NULL, "ownerId" TEXT NOT NULL);
CREATE INDEX "Project_name_idx" ON "Project"("name");
