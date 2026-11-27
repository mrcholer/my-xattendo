import unittest
from mongo_backup import validate

class MongoValidationTests(unittest.TestCase):
    def test_atlas(self):
        uri='mongodb+srv://user:encoded%40pass@cluster.example.mongodb.net/?retryWrites=true&w=majority'
        self.assertEqual(validate(uri,'my42'),(uri,'my42'))
    def test_rejected(self):
        for uri in ('mongodb://localhost','mongodb+srv://user:pass@evil.example/',
                    'mongodb+srv://user:<db_password>@cluster.example.mongodb.net/',
                    'mongodb+srv://user:pass@cluster.example.mongodb.net/?tls=false',
                    'mongodb+srv://user:pass@cluster.example.mongodb.net/?tlsAllowInvalidCertificates=true'):
            with self.subTest(uri=uri),self.assertRaises(ValueError):
                validate(uri,'my42')
    def test_database(self):
        with self.assertRaises(ValueError):
            validate('mongodb+srv://u:p@cluster.example.mongodb.net/','admin')
