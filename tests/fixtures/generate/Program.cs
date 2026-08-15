using System;
using System.IO;
using LiteDB;

class Program
{
    static string Out(string name)
    {
        var path = Path.Combine(AppContext.BaseDirectory, "../../../..", name);
        path = Path.GetFullPath(path);
        if (File.Exists(path)) File.Delete(path);
        return path;
    }

    static void Main()
    {
        using (var db = new LiteDatabase("Filename=" + Out("types.db")))
        {
            var col = db.GetCollection("types");
            col.Insert(new BsonDocument
            {
                ["_id"] = 1,
                ["str"] = "hello",
                ["i64"] = 9007199254740993L,
                ["dbl"] = 3.5,
                ["dec"] = 12345.6789M,
                ["yes"] = true,
                ["no"] = false,
                ["nil"] = BsonValue.Null,
                ["guid"] = Guid.Parse("14f704ea-db36-41b5-8446-6bafb985e254"),
                ["date"] = new DateTime(2020, 5, 17, 12, 34, 56, DateTimeKind.Utc),
                ["bin"] = new byte[] { 1, 2, 3, 255 },
                ["oid"] = new ObjectId("507f1f77bcf86cd799439011"),
                ["arr"] = new BsonArray { 1, "two", 3.5 },
                ["sub"] = new BsonDocument { ["a"] = 1 },
                ["minv"] = BsonValue.MinValue,
                ["maxv"] = BsonValue.MaxValue,
            });
            col.Insert(new BsonDocument { ["_id"] = 2, ["str"] = "second" });
        }

        using (var db = new LiteDatabase("Filename=" + Out("guids.db")))
        {
            var col = db.GetCollection("games");
            for (var i = 1; i <= 3; i++)
            {
                col.Insert(new BsonDocument
                {
                    ["_id"] = Guid.Parse($"00000000-0000-0000-0000-00000000000{i}"),
                    ["Name"] = $"Game {i}",
                });
            }
        }

        using (var db = new LiteDatabase("Filename=" + Out("big.db")))
        {
            var col = db.GetCollection("big");
            col.Insert(new BsonDocument
            {
                ["_id"] = 1,
                ["blob"] = new string('x', 20000),
                ["after"] = "end-marker",
            });
        }

        using (var db = new LiteDatabase("Filename=" + Out("multi.db")))
        {
            db.GetCollection("alpha").Insert(new BsonDocument { ["_id"] = 1, ["v"] = "a" });
            db.GetCollection("beta").Insert(new BsonDocument { ["_id"] = 1, ["v"] = "b" });
        }

        using (var db = new LiteDatabase("Filename=" + Out("empty.db")))
        {
            var col = db.GetCollection("nothing");
            col.Insert(new BsonDocument { ["_id"] = 1 });
            col.Delete(1);
        }

        using (var db = new LiteDatabase("Filename=" + Out("encrypted.db") + "; Password=secret"))
        {
            db.GetCollection("secrets").Insert(new BsonDocument { ["_id"] = 1, ["v"] = "hidden" });
        }

        Console.WriteLine("fixtures written");
    }
}
