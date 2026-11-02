ALTER TABLE "Project" RENAME COLUMN "name" TO "title";
CREATE INDEX "Project_ownerId_idx" ON "Project"("ownerId");
