# Tables

This is a script that generates declarations for Athena tables. Steps:

1. Generate the files: `python generate.py [study_name] [s3 location]`
example: `python generate.py test_genomics s3://my_bucket/omics/` 
2. The SQL files will be populated in `./sql/`. You can run those
directly in Athena.
