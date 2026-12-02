<?php
declare(strict_types=1);

namespace App\Model\Table;

use Cake\ORM\Table;

final class ChirpsTable extends Table
{
    public function initialize(array $config): void
    {
        parent::initialize($config);
        $this->belongsTo('Authors')->setStrategy('select');
    }
}
