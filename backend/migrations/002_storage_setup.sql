-- ============================================
-- Storage Bucket Setup for Artifacts
-- Run this in Supabase SQL Editor after main migration
-- ============================================

-- Create the artifacts bucket (private by default)
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'artifacts', 
    'artifacts', 
    false,
    52428800,  -- 50MB limit
    ARRAY['application/pdf', 'text/plain', 'text/markdown', 'application/json']
)
ON CONFLICT (id) DO NOTHING;

-- Policy: Users can upload files to their own folder
CREATE POLICY "Users can upload to own folder" ON storage.objects
    FOR INSERT WITH CHECK (
        bucket_id = 'artifacts' AND
        (storage.foldername(name))[1] = auth.uid()::text
    );

-- Policy: Users can view their own files
CREATE POLICY "Users can view own files" ON storage.objects
    FOR SELECT USING (
        bucket_id = 'artifacts' AND
        (storage.foldername(name))[1] = auth.uid()::text
    );

-- Policy: Users can update their own files
CREATE POLICY "Users can update own files" ON storage.objects
    FOR UPDATE USING (
        bucket_id = 'artifacts' AND
        (storage.foldername(name))[1] = auth.uid()::text
    );

-- Policy: Users can delete their own files
CREATE POLICY "Users can delete own files" ON storage.objects
    FOR DELETE USING (
        bucket_id = 'artifacts' AND
        (storage.foldername(name))[1] = auth.uid()::text
    );
