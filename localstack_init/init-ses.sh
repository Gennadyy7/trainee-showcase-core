#!/bin/sh
echo "Checking if SES email is already verified..."
if aws --endpoint-url=http://localhost:4566 ses list-identities --region us-east-1 | grep -q "no-reply@yourdomain.com"; then
    echo "Email no-reply@yourdomain.com already verified."
else
    echo "Verifying SES email identity..."
    aws --endpoint-url=http://localhost:4566 ses verify-email-identity --email-address no-reply@yourdomain.com --region us-east-1
    echo "SES email verification completed."
fi