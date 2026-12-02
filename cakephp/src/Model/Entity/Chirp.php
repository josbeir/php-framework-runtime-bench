<?php
declare(strict_types=1);

namespace App\Model\Entity;

use Cake\ORM\Entity;
use DateTimeInterface;

final class Chirp extends Entity
{
    public protected(set) int $id;

    public protected(set) string $text;

    public protected(set) int $author_id;

    public protected(set) DateTimeInterface $created_at;

    public protected(set) DateTimeInterface $updated_at;

    public protected(set) Author $author;
}
